#!/usr/bin/env python3

"""Incremental FT8/FT4 raw telegram importer V2."""

from pathlib import Path
from datetime import datetime, timezone
from collections import Counter
import fcntl
import json
import sqlite3
import tomllib
import socket

from ft8_config import CONFIG
from ft8_v2_hardware import register_hardware, resolve_hardware

STATION_ID = socket.gethostname().split(".")[0].lower()

from ft8_v2_crc import validate_crc

ROOT = Path(__file__).resolve().parent


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def pack_bits(bits):
    padding = (-len(bits)) % 8
    return (int(bits, 2) << padding).to_bytes(
        (len(bits) + 7) // 8, "big"
    )


def unpack_bits(blob, bit_count):
    return "".join(f"{byte:08b}" for byte in blob)[:bit_count]


def import_file(con, path, stats):

    with path.open("rb") as f:

        import os
        st = os.fstat(f.fileno())

        con.execute("BEGIN IMMEDIATE")

        try:
            con.execute("""
                INSERT INTO import_files (
                    filename, device_id, inode,
                    first_seen_utc, file_size
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(filename, device_id, inode)
                DO NOTHING
            """, (
                str(path), st.st_dev, st.st_ino,
                utc_now(), st.st_size
            ))

            file_id, offset, status = con.execute("""
                SELECT file_id, imported_offset, status
                FROM import_files
                WHERE filename = ?
                  AND device_id = ?
                  AND inode = ?
            """, (
                str(path), st.st_dev, st.st_ino
            )).fetchone()

            if status != "open":
                con.rollback()
                stats["skipped_files"] += 1
                return

            if st.st_size < offset:
                raise RuntimeError(
                    f"File truncated: {path}"
                )

            f.seek(offset)
            imported = 0
            crc_results = Counter()

            while f.tell() < st.st_size:

                source_offset = f.tell()
                line = f.readline(
                    st.st_size - source_offset
                )

                if not line.endswith(b"\n"):
                    break

                r = json.loads(line)

                if r["schema_version"] not in (2, 3):
                    raise ValueError(
                        "Unsupported schema version"
                    )

                bits = r["raw_bits"]
                mode = r["mode"]
                bit_count = r["bit_count"]

                if len(bits) != bit_count:
                    raise ValueError("Invalid bit count")

                if r["payload_demasked"] != (mode == "FT4"):
                    raise ValueError("Invalid masking flag")

                received, calculated, valid = validate_crc(
                    bits, mode
                )

                blob = pack_bits(bits)

                if unpack_bits(blob, bit_count) != bits:
                    raise ValueError("BLOB roundtrip failed")

                hardware_type = r.get("hardware_type")
                hardware_serial = r.get("hardware_serial")

                if not isinstance(hardware_type, str):
                    hardware_type = None

                if not isinstance(hardware_serial, str):
                    hardware_serial = None

                receiver_id, antenna_id = resolve_hardware(
                    CONFIG,
                    STATION_ID,
                    r["channel"],
                    schema_version=r["schema_version"],
                    timestamp=r["timestamp"],
                    hardware_type=hardware_type,
                    hardware_serial=hardware_serial,
                    source_file=path.name
                )

                # Explicit identity fields must never trigger
                # legacy channel-based hardware resolution.
                if r["schema_version"] == 2 and (
                    "hardware_type" in r
                    or "hardware_serial" in r
                ):
                    receiver_id, antenna_id = None, None

                con.execute("""
                    INSERT INTO raw_telegrams (
                        file_id,
                        source_offset,
                        schema_version,
                        timestamp_utc,
                        mode,
                        channel,
                        receiver_id,
                        antenna_id,
                        base_frequency_hz,
                        frequency_offset_hz,
                        time_offset_raw_s,
                        snr_db,
                        decoder_pass,
                        correct_bits,
                        decoder_info,
                        disposition,
                        payload_demasked,
                        bit_count,
                        raw_bits,
                        crc_received,
                        crc_calculated,
                        crc_valid,
                        imported_utc,
                        hardware_type,
                        hardware_serial
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                """, (
                    file_id,
                    source_offset,
                    r["schema_version"],
                    r["timestamp"],
                    mode,
                    r["channel"],
                    receiver_id,
                    antenna_id,
                    r["base_frequency_hz"],
                    r["frequency_offset_hz"],
                    r["time_offset_raw_s"],
                    r["snr_db"],
                    r["pass"],
                    r["correct_bits"],
                    r["decoder_info"],
                    r["disposition"],
                    int(r["payload_demasked"]),
                    bit_count,
                    blob,
                    received,
                    calculated,
                    None if valid is None else int(valid),
                    utc_now(),
                    hardware_type,
                    hardware_serial
                ))

                imported += 1
                offset = f.tell()

                if valid is None:
                    crc_results["crc_pending"] += 1
                elif valid:
                    crc_results["crc_ok"] += 1
                else:
                    crc_results["crc_failed"] += 1

            con.execute("""
                UPDATE import_files
                SET imported_offset = ?,
                    imported_records = imported_records + ?,
                    file_size = ?,
                    last_import_utc = ?
                WHERE file_id = ?
            """, (
                offset, imported, st.st_size,
                utc_now(), file_id
            ))

            con.commit()

            stats["imported"] += imported
            stats["files"] += 1
            stats.update(crc_results)

            print(
                f"{path.name}: "
                f"{imported} imported, "
                f"offset={offset}"
            )

        except Exception:
            con.rollback()
            raise


def main():

    with (ROOT / "config.local.toml").open("rb") as f:
        config = tomllib.load(f)["raw_logging"]

    if not config["enabled"]:
        print("V2 importer disabled.")
        return

    directory = (
        ROOT / Path(config["log_directory"]).expanduser()
    ).resolve()

    db = (
        ROOT / Path(config["database"]).expanduser()
    ).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("V1 database protected.")

    if not db.is_file():
        raise SystemExit(f"Database missing: {db}")

    if not directory.is_dir():
        raise SystemExit(f"Log directory missing: {directory}")

    with (ROOT / ".ft8_v2_import.lock").open("a") as lock:

        try:
            fcntl.flock(
                lock.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError:
            print("Another V2 importer is running.")
            return

        con = sqlite3.connect(
            db.as_uri() + "?mode=rw",
            uri=True,
            timeout=30
        )

        stats = Counter()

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

            with con:
                register_hardware(con, CONFIG)

            print(f"Station ID: {STATION_ID}")

            for path in sorted(directory.glob("*.jsonl")):
                try:
                    import_file(con, path, stats)
                except Exception as exc:
                    stats["errors"] += 1
                    print(f"ERROR: {path.name}: {exc}")

            print("\n=== V2 IMPORT SUMMARY ===")

            for key in (
                "files", "imported", "crc_ok",
                "crc_failed", "crc_pending",
                "skipped_files", "errors"
            ):
                print(f"{key:20s} {stats[key]:10d}")

            print("\n=== DATABASE ===")

            total = con.execute(
                "SELECT COUNT(*) FROM raw_telegrams"
            ).fetchone()[0]

            print(f"Total raw telegrams: {total}")

            for row in con.execute("""
                SELECT mode, disposition, COUNT(*)
                FROM raw_telegrams
                GROUP BY mode, disposition
                ORDER BY mode, disposition
            """):
                print(*row)

        finally:
            con.close()

        if stats["errors"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
