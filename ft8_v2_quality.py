#!/usr/bin/env python3
"""Reception and decoder quality statistics for FT8 V2."""

import json
import sqlite3

from datetime import datetime, timezone
from pathlib import Path

from ft8_config import CONFIG, ROOT
from ft8_v2_decode import DECODER_VERSION

QUALITY_VERSION = "0.1.1"


def percentage(value, total):
    return round(100.0 * value / total, 4) if total else None


def collect_quality(con):
    version = DECODER_VERSION

    raw = con.execute("""
        SELECT COUNT(*),
               COUNT(CASE WHEN disposition = 'accepted' THEN 1 END),
               COUNT(CASE WHEN disposition = 'duplicate' THEN 1 END),
               COUNT(CASE WHEN crc_valid = 1 THEN 1 END),
               COUNT(CASE WHEN crc_valid = 0 THEN 1 END),
               COUNT(CASE WHEN crc_valid IS NULL THEN 1 END),
               COUNT(CASE WHEN disposition = 'accepted'
                               AND crc_valid = 1 THEN 1 END)
        FROM raw_telegrams
        WHERE schema_version >= 2
    """).fetchone()

    total, accepted, duplicates, valid, invalid, unknown, eligible = raw

    decoded = dict(con.execute("""
        SELECT d.decode_status, COUNT(*)
        FROM decoded_telegrams d
        JOIN raw_telegrams r USING (telegram_id)
        WHERE d.decoder_version = ?
          AND r.disposition = 'accepted'
          AND r.crc_valid = 1
        GROUP BY d.decode_status
    """, (version,)))

    processed = sum(decoded.values())

    locator_count, sender_locator_count = con.execute("""
        SELECT COUNT(d.locator),
               COUNT(CASE WHEN d.locator IS NOT NULL
                               AND d.locator_role = 'sender'
                          THEN 1 END)
        FROM decoded_telegrams d
        JOIN raw_telegrams r USING (telegram_id)
        WHERE d.decoder_version = ?
          AND r.disposition = 'accepted'
          AND r.crc_valid = 1
    """, (version,)).fetchone()

    callsigns, observations = con.execute("""
        SELECT COUNT(*), COALESCE(SUM(observations), 0)
        FROM known_callsigns
        WHERE decoder_version = ?
    """, (version,)).fetchone()

    hash_stats = {}

    for width in (10, 12, 22):
        indexed, distinct_values, collisions, maximum = con.execute("""
            SELECT COALESCE(SUM(candidates), 0),
                   COUNT(*),
                   COUNT(CASE WHEN candidates > 1 THEN 1 END),
                   COALESCE(MAX(candidates), 0)
            FROM (
                SELECT hash_value, COUNT(*) AS candidates
                FROM callsign_hashes
                WHERE decoder_version = ?
                  AND hash_width = ?
                GROUP BY hash_value
            )
        """, (version, width)).fetchone()

        refs, unresolved, unique, ambiguous = con.execute("""
            SELECT COUNT(*),
                   COUNT(CASE WHEN candidates = 0 THEN 1 END),
                   COUNT(CASE WHEN candidates = 1 THEN 1 END),
                   COUNT(CASE WHEN candidates > 1 THEN 1 END)
            FROM (
                SELECT (
                    SELECT COUNT(*)
                    FROM callsign_hashes h
                    WHERE h.decoder_version = t.decoder_version
                      AND h.hash_width = t.hash_width
                      AND h.hash_value = t.hash_value
                ) AS candidates
                FROM telegram_hash_refs t
                WHERE t.decoder_version = ?
                  AND t.hash_width = ?
            )
        """, (version, width)).fetchone()

        hash_stats[str(width)] = {
            "hash_space": 2 ** width,
            "indexed_callsigns": indexed,
            "distinct_hashes": distinct_values,
            "collision_groups": collisions,
            "max_candidates": maximum,
            "occupancy_pct": percentage(distinct_values, 2 ** width),
            "references": refs,
            "unique_candidates": unique,
            "unresolved": unresolved,
            "collisions": ambiguous,
            "unique_candidate_pct": percentage(unique, refs),
        }

    hash_total = {
        key: sum(h[key] for h in hash_stats.values())
        for key in (
            "references",
            "unique_candidates",
            "unresolved",
            "collisions",
        )
    }

    hash_total["unique_candidate_pct"] = percentage(
        hash_total["unique_candidates"],
        hash_total["references"],
    )

    assert valid + invalid + unknown == total
    assert processed <= eligible

    for stats in (*hash_stats.values(), hash_total):
        assert stats["references"] == (
            stats["unique_candidates"]
            + stats["unresolved"]
            + stats["collisions"]
        )

    return {
        "quality_version": QUALITY_VERSION,
        "decoder_version": version,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "raw": {
            "events": total,
            "accepted": accepted,
            "duplicates": duplicates,
            "duplicate_pct": percentage(duplicates, total),
            "crc_valid": valid,
            "crc_invalid": invalid,
            "crc_unknown": unknown,
            "crc_valid_pct": percentage(valid, valid + invalid),
            "eligible_for_decoding": eligible,
        },
        "decoder": {
            "processed": processed,
            "pending": eligible - processed,
            "processed_pct": percentage(processed, eligible),
            "statuses": decoded,
            "with_locator": locator_count,
            "with_sender_locator": sender_locator_count,
            "locator_pct": percentage(locator_count, processed),
        },
        "callsigns": {
            "known": callsigns,
            "observations": observations,
        },
        "hash": hash_stats,
        "hash_total": hash_total,
    }


def main():
    db = (
        ROOT / Path(CONFIG["raw_logging"]["database"]).expanduser()
    ).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("V1 database protected.")

    with sqlite3.connect(
        db.as_uri() + "?mode=ro",
        uri=True,
        timeout=30,
    ) as con:
        con.execute("BEGIN")
        data = collect_quality(con)

    print(json.dumps(data, ensure_ascii=False, indent=2))
    print("Quality statistics consistency checks: OK")


if __name__ == "__main__":
    main()
