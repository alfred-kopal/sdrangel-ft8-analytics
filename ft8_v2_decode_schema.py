"""Persistent callsign index and decoder dependencies."""

import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS known_callsigns (
    callsign TEXT NOT NULL,
    decoder_version TEXT NOT NULL,
    first_telegram_id INTEGER NOT NULL
        REFERENCES raw_telegrams(telegram_id),
    first_seen_utc TEXT NOT NULL,
    last_telegram_id INTEGER NOT NULL
        REFERENCES raw_telegrams(telegram_id),
    last_seen_utc TEXT NOT NULL,
    observations INTEGER NOT NULL DEFAULT 1
        CHECK(observations >= 1),
    PRIMARY KEY(callsign, decoder_version)
) STRICT;

CREATE TABLE IF NOT EXISTS callsign_hashes (
    decoder_version TEXT NOT NULL,
    hash_width INTEGER NOT NULL
        CHECK(hash_width IN (10, 12, 22)),
    hash_value INTEGER NOT NULL
        CHECK(hash_value >= 0
            AND hash_value < (1 << hash_width)),
    callsign TEXT NOT NULL,
    PRIMARY KEY(
        decoder_version, hash_width, hash_value, callsign
    ),
    FOREIGN KEY(callsign, decoder_version)
        REFERENCES known_callsigns(callsign, decoder_version)
) STRICT;

CREATE TABLE IF NOT EXISTS telegram_hash_refs (
    telegram_id INTEGER NOT NULL,
    decoder_version TEXT NOT NULL,
    field_name TEXT NOT NULL
        CHECK(field_name IN ('call1', 'call2', 'call3')),
    hash_width INTEGER NOT NULL
        CHECK(hash_width IN (10, 12, 22)),
    hash_value INTEGER NOT NULL
        CHECK(hash_value >= 0
            AND hash_value < (1 << hash_width)),
    PRIMARY KEY(telegram_id, decoder_version, field_name),
    FOREIGN KEY(telegram_id, decoder_version)
        REFERENCES decoded_telegrams(
            telegram_id, decoder_version
        )
) STRICT;

CREATE INDEX IF NOT EXISTS idx_telegram_hash_lookup
    ON telegram_hash_refs(
        decoder_version, hash_width, hash_value
    );

CREATE INDEX IF NOT EXISTS idx_callsign_hash_callsign
    ON callsign_hashes(callsign, decoder_version);

CREATE INDEX IF NOT EXISTS idx_decoded_version_status
    ON decoded_telegrams(decoder_version, decode_status);
"""


def initialize(database="ft8_v2.sqlite"):
    with sqlite3.connect(
        f"file:{database}?mode=rw",
        uri=True,
        timeout=30
    ) as con:
        con.execute("PRAGMA foreign_keys=ON")

        try:
            con.executescript(
                "BEGIN IMMEDIATE;\n" + SCHEMA
            )

            violations = con.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if violations:
                raise RuntimeError(violations)

            con.commit()

        except Exception:
            con.rollback()
            raise

        print("Decoder schema initialized.")

        for table in (
            "known_callsigns",
            "callsign_hashes",
            "telegram_hash_refs",
            "decoded_telegrams"
        ):
            count = con.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"{table:24s} {count:8d}")

        print(
            "Integrity:",
            con.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]
        )

        print("Foreign keys: OK")


if __name__ == "__main__":
    initialize()
