#!/usr/bin/env python3

"""Initialize the FT8/FT4 V2 raw telegram database."""

from pathlib import Path
from datetime import datetime, timezone
import sqlite3
import tomllib

ROOT = Path(__file__).resolve().parent
SCHEMA_VERSION = 4


def main():
    with (ROOT / "config.local.toml").open("rb") as f:
        config = tomllib.load(f)

    db = (ROOT / Path(
        config["raw_logging"]["database"]
    ).expanduser()).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("ABBRUCH: V1-Datenbank geschuetzt.")

    if db.exists():
        raise SystemExit(f"ABBRUCH: Datenbank existiert bereits: {db}")

    con = sqlite3.connect(db)

    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("PRAGMA synchronous=FULL")
        con.execute("PRAGMA foreign_keys=ON")

        con.executescript("""
        BEGIN IMMEDIATE;

        CREATE TABLE schema_metadata (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        ) STRICT;

        CREATE TABLE receivers (
            receiver_id TEXT PRIMARY KEY,
            manufacturer TEXT,
            model TEXT,
            serial_number TEXT,
            station_id TEXT,
            description TEXT,
            hardware_type TEXT
        ) STRICT;

        CREATE TABLE antennas (
            antenna_id TEXT PRIMARY KEY,
            manufacturer TEXT,
            model TEXT,
            antenna_type TEXT,
            latitude REAL,
            longitude REAL,
            description TEXT
        ) STRICT;

        CREATE TABLE import_files (
            file_id INTEGER PRIMARY KEY,
            filename TEXT NOT NULL,
            device_id INTEGER NOT NULL,
            inode INTEGER NOT NULL,
            imported_offset INTEGER NOT NULL DEFAULT 0
                CHECK(imported_offset >= 0),
            imported_records INTEGER NOT NULL DEFAULT 0,
            file_size INTEGER,
            sha256 TEXT,
            first_seen_utc TEXT NOT NULL,
            last_import_utc TEXT,
            verified_utc TEXT,
            backup_verified_utc TEXT,
            archived_path TEXT,
            status TEXT NOT NULL DEFAULT 'open'
                CHECK(status IN (
                    'open', 'completed', 'verified',
                    'compressed', 'deleted', 'error'
                )),
            UNIQUE(filename, device_id, inode)
        ) STRICT;

        CREATE TABLE raw_telegrams (
            telegram_id INTEGER PRIMARY KEY,
            file_id INTEGER NOT NULL
                REFERENCES import_files(file_id),
            source_offset INTEGER NOT NULL,
            schema_version INTEGER NOT NULL,
            timestamp_utc TEXT NOT NULL,
            mode TEXT NOT NULL
                CHECK(mode IN ('FT8', 'FT4')),
            channel TEXT NOT NULL,
            receiver_id TEXT REFERENCES receivers(receiver_id),
            antenna_id TEXT REFERENCES antennas(antenna_id),
            base_frequency_hz INTEGER NOT NULL,
            frequency_offset_hz REAL,
            time_offset_raw_s REAL,
            snr_db REAL,
            decoder_pass INTEGER,
            correct_bits INTEGER,
            decoder_info TEXT,
            disposition TEXT NOT NULL,
            payload_demasked INTEGER
                CHECK(payload_demasked IN (0, 1)),
            bit_count INTEGER,
            raw_bits BLOB,
            crc_received INTEGER,
            crc_calculated INTEGER,
            crc_valid INTEGER
                CHECK(crc_valid IN (0, 1)),
            imported_utc TEXT NOT NULL,
            hardware_type TEXT,
            hardware_serial TEXT,
            raw_text BLOB,
    CHECK (
        (
            schema_version=1
            AND mode='FT8'
            AND raw_text IS NOT NULL
            AND length(raw_text)>0
            AND raw_bits IS NULL
            AND bit_count IS NULL
            AND payload_demasked IS NULL
            AND time_offset_raw_s IS NULL
            AND crc_received IS NULL
            AND crc_calculated IS NULL
            AND crc_valid IS NULL
        )
        OR
        (
            schema_version>=2
            AND raw_text IS NULL
            AND raw_bits IS NOT NULL
            AND bit_count IS NOT NULL
            AND payload_demasked IS NOT NULL
            AND (
                (mode='FT8' AND bit_count=174
                    AND length(raw_bits)=22)
                OR
                (mode='FT4' AND bit_count=91
                    AND length(raw_bits)=12)
            )
        )
    ),
            UNIQUE(file_id, source_offset)
        ) STRICT;

        CREATE TABLE decoded_telegrams (
            telegram_id INTEGER NOT NULL
                REFERENCES raw_telegrams(telegram_id),
            decoder_version TEXT NOT NULL,
            decoded_utc TEXT NOT NULL,
            i3 INTEGER,
            n3 INTEGER,
            message_type TEXT,
            call1 TEXT,
            call2 TEXT,
            locator TEXT,
            locator_role TEXT,
            message_text TEXT,
            decoded_fields TEXT,
            decode_status TEXT NOT NULL,
            PRIMARY KEY(telegram_id, decoder_version)
        ) STRICT;

        CREATE INDEX idx_raw_timestamp
            ON raw_telegrams(timestamp_utc);

        CREATE INDEX idx_raw_mode_timestamp
            ON raw_telegrams(mode, timestamp_utc);

        CREATE INDEX idx_raw_frequency
            ON raw_telegrams(base_frequency_hz);

        CREATE INDEX idx_raw_receiver
            ON raw_telegrams(receiver_id, timestamp_utc);

        CREATE INDEX idx_decoded_call1
            ON decoded_telegrams(call1);

        CREATE INDEX idx_decoded_call2
            ON decoded_telegrams(call2);

        CREATE INDEX idx_decoded_locator
            ON decoded_telegrams(locator);

        CREATE INDEX idx_decoded_type
            ON decoded_telegrams(message_type);
        """)

        metadata = {
            "schema_version": str(SCHEMA_VERSION),
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "bit_encoding": "MSB-first, zero-padded on right",
            "description": "FT8/FT4 raw telegram archive V2"
        }

        con.executemany(
            "INSERT INTO schema_metadata VALUES (?, ?)",
            metadata.items()
        )

        con.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        con.commit()

        print(f"Datenbank: {db}")
        print(f"Schema-Version: {SCHEMA_VERSION}")
        print("Journal-Modus:", con.execute(
            "PRAGMA journal_mode"
        ).fetchone()[0])

        print("\n=== TABELLEN ===")
        for (name,) in con.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table' ORDER BY name
        """):
            print(name)

        print("\nIntegritaetspruefung:", con.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0])

        print("Foreign-Key-Verletzungen:", len(con.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()))

    finally:
        con.close()

    print(f"Datenbankgroesse: {db.stat().st_size:,} Bytes")


if __name__ == "__main__":
    main()
