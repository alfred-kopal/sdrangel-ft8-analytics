#!/usr/bin/env python3
"""Incremental, transactional FT8 V2 payload processing."""

import fcntl
import json
import sqlite3

from collections import Counter
from pathlib import Path

from ft8_config import CONFIG, ROOT
from ft8_v2_import import unpack_bits, utc_now
from ft8_v2_decode import (
    DECODER_VERSION,
    CallsignHashIndex,
    callsign_hash,
    decode_payload,
)

BATCH_SIZE = 10000
VERSION = DECODER_VERSION
FIELDS = ("call1", "call2", "call3")


def load_index(con):
    index = CallsignHashIndex()

    for (callsign,) in con.execute("""
        SELECT callsign
        FROM known_callsigns
        WHERE decoder_version = ?
    """, (VERSION,)):
        if not index.add(callsign):
            raise RuntimeError(
                f"Invalid persisted callsign: {callsign}"
            )

    return index


def observed_callsigns(result):
    calls = set()

    for key in FIELDS:
        field = result.get(key)

        if not field:
            continue

        if field.get("category") not in (
            "standard_callsign",
            "nonstandard_callsign"
        ):
            continue

        call = field.get("callsign")

        if call:
            calls.add(call)

    return calls


def register_callsigns(con, index, row, result, stats):
    telegram_id, timestamp, blob, count = row
    changed = set()

    for call in observed_callsigns(result):

        if call not in index.callsigns:

            if not index.add(call):
                stats["rejected_callsigns"] += 1
                continue

            con.execute("""
                INSERT INTO known_callsigns (
                    callsign, decoder_version,
                    first_telegram_id, first_seen_utc,
                    last_telegram_id, last_seen_utc,
                    observations
                )
                VALUES (?, ?, ?, ?, ?, ?, 1)
            """, (
                call, VERSION,
                telegram_id, timestamp,
                telegram_id, timestamp
            ))

            stats["new_callsigns"] += 1

            for width in index.WIDTHS:
                value = callsign_hash(call, width)

                con.execute("""
                    INSERT INTO callsign_hashes (
                        decoder_version, hash_width,
                        hash_value, callsign
                    )
                    VALUES (?, ?, ?, ?)
                """, (VERSION, width, value, call))

                changed.add((width, value))
                stats["new_hash_entries"] += 1

        else:
            con.execute("""
                UPDATE known_callsigns
                SET observations = observations + 1,
                    first_telegram_id = CASE
                        WHEN ? < first_seen_utc
                        THEN ?
                        ELSE first_telegram_id
                    END,
                    first_seen_utc = MIN(first_seen_utc, ?),
                    last_telegram_id = CASE
                        WHEN ? >= last_seen_utc
                        THEN ?
                        ELSE last_telegram_id
                    END,
                    last_seen_utc = MAX(last_seen_utc, ?)
                WHERE callsign = ?
                  AND decoder_version = ?
            """, (
                timestamp, telegram_id, timestamp,
                timestamp, telegram_id, timestamp,
                call, VERSION
            ))

    return changed


def direct_callsign(result, key):
    field = result.get(key)

    if not field:
        return None

    return field.get("callsign")


def store_result(con, telegram_id, result):
    con.execute("""
        INSERT INTO decoded_telegrams (
            telegram_id, decoder_version,
            decoded_utc, i3, n3,
            message_type, call1, call2,
            locator, locator_role,
            message_text, decoded_fields,
            decode_status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(telegram_id, decoder_version)
        DO UPDATE SET
            decoded_utc = excluded.decoded_utc,
            i3 = excluded.i3,
            n3 = excluded.n3,
            message_type = excluded.message_type,
            call1 = excluded.call1,
            call2 = excluded.call2,
            locator = excluded.locator,
            locator_role = excluded.locator_role,
            message_text = excluded.message_text,
            decoded_fields = excluded.decoded_fields,
            decode_status = excluded.decode_status
    """, (
        telegram_id,
        VERSION,
        utc_now(),
        result["i3"],
        result["n3"],
        result["message_type"],
        direct_callsign(result, "call1"),
        direct_callsign(result, "call2"),
        result.get("locator"),
        result.get("locator_role"),
        result.get("message_text"),
        json.dumps(
            result,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":")
        ),
        result["decode_status"]
    ))

    con.execute("""
        DELETE FROM telegram_hash_refs
        WHERE telegram_id = ?
          AND decoder_version = ?
    """, (telegram_id, VERSION))

    for key in FIELDS:
        field = result.get(key)

        if not field:
            continue

        if field.get("category") != "callsign_hash":
            continue

        con.execute("""
            INSERT INTO telegram_hash_refs (
                telegram_id, decoder_version,
                field_name, hash_width, hash_value
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            telegram_id, VERSION, key,
            field["hash_width"],
            field["hash_value"]
        ))


def process_batch(con):
    stats = Counter()
    statuses = Counter()

    con.execute("BEGIN IMMEDIATE")

    try:
        rows = con.execute("""
            SELECT r.telegram_id, r.timestamp_utc,
                   r.raw_bits, r.bit_count
            FROM raw_telegrams AS r
            WHERE r.mode = 'FT8'
              AND r.crc_valid = 1
              AND r.disposition = 'accepted'
              AND NOT EXISTS (
                  SELECT 1
                  FROM decoded_telegrams AS d
                  WHERE d.telegram_id = r.telegram_id
                    AND d.decoder_version = ?
              )
            ORDER BY r.telegram_id
            LIMIT ?
        """, (VERSION, BATCH_SIZE)).fetchall()

        if not rows:
            con.commit()
            return stats, statuses

        index = load_index(con)
        changed = set()

        # Phase 1: register directly transmitted callsigns.
        for row in rows:
            telegram_id, timestamp, blob, count = row
            payload = unpack_bits(blob, count)[:77]
            result = decode_payload(payload)

            changed.update(
                register_callsigns(
                    con, index, row, result, stats
                )
            )

        # Identify existing telegrams affected by new hashes.
        affected = set()

        for width, value in changed:
            affected.update(
                telegram_id
                for (telegram_id,) in con.execute("""
                    SELECT telegram_id
                    FROM telegram_hash_refs
                    WHERE decoder_version = ?
                      AND hash_width = ?
                      AND hash_value = ?
                """, (VERSION, width, value))
            )

        # Phase 2: decode new telegrams.
        for telegram_id, timestamp, blob, count in rows:
            payload = unpack_bits(blob, count)[:77]
            result = decode_payload(payload, index)

            store_result(con, telegram_id, result)

            stats["newly_decoded"] += 1
            statuses[result["decode_status"]] += 1

        # Phase 3: reevaluate affected historical telegrams.
        for telegram_id in sorted(affected):
            blob, count = con.execute("""
                SELECT raw_bits, bit_count
                FROM raw_telegrams
                WHERE telegram_id = ?
            """, (telegram_id,)).fetchone()

            payload = unpack_bits(blob, count)[:77]
            result = decode_payload(payload, index)

            store_result(con, telegram_id, result)

            stats["reevaluated"] += 1

        stats["known_callsigns"] = len(index.callsigns)
        stats["changed_hashes"] = len(changed)

        con.commit()

    except Exception:
        con.rollback()
        raise

    return stats, statuses


def main():
    config = CONFIG["raw_logging"]

    if not config["enabled"]:
        print("V2 processing disabled.")
        return

    db = (
        ROOT / Path(config["database"]).expanduser()
    ).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("V1 database protected.")

    if not db.is_file():
        raise SystemExit(f"Database missing: {db}")

    lock_path = ROOT / ".ft8_v2_process.lock"

    with lock_path.open("a") as lock:

        try:
            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError:
            print("Another V2 processor is running.")
            return

        con = sqlite3.connect(
            db.as_uri() + "?mode=rw",
            uri=True,
            timeout=30
        )

        try:
            con.execute("PRAGMA foreign_keys=ON")
            con.execute("PRAGMA synchronous=FULL")
            con.execute("PRAGMA busy_timeout=30000")

            version = con.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            if version not in (3, 4):
                raise RuntimeError(
                    f"Unexpected database version: {version}"
                )

            stats, statuses = process_batch(con)

            print(f"=== V2 PROCESSOR {VERSION} ===")

            for key in (
                "newly_decoded",
                "reevaluated",
                "new_callsigns",
                "new_hash_entries",
                "changed_hashes",
                "rejected_callsigns"
            ):
                print(f"{key:24s} {stats[key]:10d}")

            print("\n=== NEW DECODING RESULTS ===")

            for key, value in statuses.most_common():
                print(f"{key:24s} {value:10d}")

            print("\n=== PERSISTENT DATABASE ===")

            for table in (
                "known_callsigns",
                "callsign_hashes",
                "telegram_hash_refs",
                "decoded_telegrams"
            ):
                count = con.execute(
                    f"SELECT COUNT(*) FROM {table} "
                    "WHERE decoder_version = ?",
                    (VERSION,)
                ).fetchone()[0]

                print(f"{table:24s} {count:10d}")

            pending = con.execute("""
                SELECT COUNT(*)
                FROM raw_telegrams AS r
                WHERE r.mode = 'FT8'
                  AND r.crc_valid = 1
                  AND r.disposition = 'accepted'
                  AND NOT EXISTS (
                      SELECT 1
                      FROM decoded_telegrams AS d
                      WHERE d.telegram_id = r.telegram_id
                        AND d.decoder_version = ?
                  )
            """, (VERSION,)).fetchone()[0]

            print(f"{'pending':24s} {pending:10d}")

        finally:
            con.close()


if __name__ == "__main__":
    main()
