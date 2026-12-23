#!/usr/bin/env python3
"""Transactional SQLite migrations for database schemas 2, 3 and 4."""

SCHEMA_VERSION = 4


def migrate_v2_to_v3(con):
    if con.in_transaction:
        raise RuntimeError("Active transaction")

    con.execute("BEGIN IMMEDIATE")

    try:
        version = con.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if version != 2:
            raise RuntimeError(
                f"Expected schema 2, found {version}"
            )

        metadata = con.execute("""
            SELECT value FROM schema_metadata
            WHERE key = 'schema_version'
        """).fetchone()

        if metadata != ("2",):
            raise RuntimeError("Schema metadata mismatch")

        con.execute("""
            ALTER TABLE receivers
            ADD COLUMN hardware_type TEXT
        """)

        con.execute("""
            ALTER TABLE raw_telegrams
            ADD COLUMN hardware_type TEXT
        """)

        con.execute("""
            ALTER TABLE raw_telegrams
            ADD COLUMN hardware_serial TEXT
        """)

        con.execute("""
            UPDATE schema_metadata
            SET value = '3'
            WHERE key = 'schema_version'
        """)

        con.execute("PRAGMA user_version=3")

        if con.execute(
            "PRAGMA foreign_key_check"
        ).fetchone() is not None:
            raise RuntimeError("Foreign key violations")

        con.commit()

    except Exception:
        con.rollback()
        raise


RAW_TELEGRAMS_V4 = """
CREATE TABLE raw_telegrams_new (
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
"""


def migrate_v3_to_v4(con):
    """Upgrade schema 3 while preserving native telegrams and IDs."""
    if con.in_transaction:
        raise RuntimeError("Active transaction")

    foreign_keys = con.execute(
        "PRAGMA foreign_keys"
    ).fetchone()[0]

    try:
        con.execute("PRAGMA foreign_keys=OFF")

        if con.execute("PRAGMA foreign_keys").fetchone()[0]:
            raise RuntimeError("Cannot suspend foreign key enforcement")

        con.execute("BEGIN IMMEDIATE")

        version = con.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if version != 3:
            raise RuntimeError(
                f"Expected schema 3, found {version}"
            )

        metadata = con.execute("""
            SELECT value FROM schema_metadata
            WHERE key = 'schema_version'
        """).fetchone()

        if metadata is None or metadata[0] != "3":
            raise RuntimeError("Schema metadata mismatch")

        columns = [
            row[1] for row in con.execute(
                "PRAGMA main.table_info(raw_telegrams)"
            )
        ]

        if not columns or "raw_text" in columns:
            raise RuntimeError("Unexpected raw telegram schema")

        objects = [
            row[0] for row in con.execute("""
                SELECT sql FROM main.sqlite_master
                WHERE tbl_name = 'raw_telegrams'
                  AND type IN ('index', 'trigger')
                  AND sql IS NOT NULL
                ORDER BY type, name
            """)
        ]

        before = con.execute(
            "SELECT COUNT(*) FROM main.raw_telegrams"
        ).fetchone()[0]

        con.execute(RAW_TELEGRAMS_V4)

        new_columns = [
            row[1] for row in con.execute(
                "PRAGMA main.table_info(raw_telegrams_new)"
            )
        ]

        if set(new_columns) != set(columns) | {"raw_text"}:
            raise RuntimeError("Unexpected column changes")

        names = ", ".join(
            '"' + name.replace('"', '""') + '"'
            for name in columns
        )

        con.execute(
            f"INSERT INTO main.raw_telegrams_new ({names}) "
            f"SELECT {names} FROM main.raw_telegrams"
        )

        after = con.execute(
            "SELECT COUNT(*) FROM main.raw_telegrams_new"
        ).fetchone()[0]

        if before != after:
            raise RuntimeError("Telegram count mismatch")

        differences = " OR ".join(
            f'a."{name}" IS NOT b."{name}"'
            for name in columns
        )

        changed = con.execute(f"""
            SELECT 1
            FROM main.raw_telegrams AS a
            LEFT JOIN main.raw_telegrams_new AS b
              ON a.telegram_id = b.telegram_id
            WHERE {differences}
            LIMIT 1
        """).fetchone()

        if changed is not None:
            raise RuntimeError("Original telegram data changed")

        con.execute("DROP TABLE main.raw_telegrams")

        con.execute("""
            ALTER TABLE main.raw_telegrams_new
            RENAME TO raw_telegrams
        """)

        for sql in objects:
            con.execute(sql)

        con.execute("""
            UPDATE main.schema_metadata
            SET value = '4'
            WHERE key = 'schema_version'
        """)

        con.execute("PRAGMA main.user_version=4")

        if con.execute(
            "PRAGMA main.foreign_key_check"
        ).fetchone() is not None:
            raise RuntimeError("Foreign key violations")

        if con.execute(
            "PRAGMA main.quick_check"
        ).fetchone()[0] != "ok":
            raise RuntimeError("SQLite integrity check failed")

        con.commit()

    except BaseException:
        if con.in_transaction:
            con.rollback()
        raise

    finally:
        con.execute(f"PRAGMA foreign_keys={foreign_keys}")
