#!/usr/bin/env python3
"""Incremental country/callsign aggregation for SDRangel FT8."""

import hashlib
import sqlite3
from pathlib import Path

from ft8_country import CTY_FILE, CountryDatabase
from ft8_country_stats import sender

ROOT = Path(__file__).resolve().parent
DB = ROOT / "ft8.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ft8_country_callsigns (
    country TEXT NOT NULL,
    callsign TEXT NOT NULL,
    rx_count INTEGER NOT NULL,
    snr_sum INTEGER NOT NULL,
    snr_count INTEGER NOT NULL,
    last_rx_utc TEXT,
    PRIMARY KEY (country, callsign)
);

CREATE TABLE IF NOT EXISTS ft8_country_progress (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_raw_id INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    unclassified INTEGER NOT NULL
);
"""


def fingerprint():
    """Track CTY data and both classification implementations."""
    h = hashlib.sha256()

    for path in (
        CTY_FILE,
        ROOT / "ft8_country.py",
        ROOT / "ft8_country_stats.py",
    ):
        h.update(path.read_bytes())

    return h.hexdigest()


def aggregate():
    reference = fingerprint()
    cty = CountryDatabase()

    with sqlite3.connect(DB, timeout=30) as db:
        # executescript can commit an existing transaction.
        # Therefore schema initialization precedes BEGIN.
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")

        progress = db.execute("""
            SELECT last_raw_id, fingerprint, unclassified
            FROM ft8_country_progress WHERE id = 1
        """).fetchone()

        rebuild = progress is None or progress[1] != reference

        if rebuild:
            db.execute("DELETE FROM ft8_country_callsigns")
            checkpoint = 0
            unclassified = 0
        else:
            checkpoint = progress[0]
            unclassified = progress[2]

        processed = 0
        classified = 0
        last_id = checkpoint

        rows = db.execute("""
            SELECT raw_id, timestamp_utc, message, snr_db,
                   direction, parse_error
            FROM ft8_decoded
            WHERE raw_id > ?
            ORDER BY raw_id
        """, (checkpoint,))

        for raw_id, timestamp, message, snr, direction, error in rows:
            last_id = raw_id

            if direction != "Rx" or error is not None:
                continue

            processed += 1
            call = sender(message) if message else None
            country = cty.lookup(call) if call else None

            if not country:
                unclassified += 1
                continue

            classified += 1
            db.execute("""
                INSERT INTO ft8_country_callsigns
                    (country, callsign, rx_count, snr_sum,
                     snr_count, last_rx_utc)
                VALUES (?, ?, 1, ?, ?, ?)
                ON CONFLICT(country, callsign) DO UPDATE SET
                    rx_count = rx_count + 1,
                    snr_sum = snr_sum + excluded.snr_sum,
                    snr_count = snr_count + excluded.snr_count,
                    last_rx_utc = CASE
                        WHEN last_rx_utc IS NULL
                          OR excluded.last_rx_utc > last_rx_utc
                        THEN excluded.last_rx_utc
                        ELSE last_rx_utc
                    END
            """, (
                country, call,
                snr if snr is not None else 0,
                1 if snr is not None else 0,
                timestamp,
            ))

        db.execute("""
            INSERT INTO ft8_country_progress
                (id, last_raw_id, fingerprint, unclassified)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                last_raw_id = excluded.last_raw_id,
                fingerprint = excluded.fingerprint,
                unclassified = excluded.unclassified
        """, (last_id, reference, unclassified))

    print("Neuberechnung:", "Ja" if rebuild else "Nein")
    print("Neue RX-Telegramme:", processed)
    print("Davon zugeordnet:", classified)
    print("Nicht zugeordnet (gesamt):", unclassified)
    print("Letzte Raw-ID:", last_id)


if __name__ == "__main__":
    aggregate()
