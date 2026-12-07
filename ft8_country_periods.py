#!/usr/bin/env python3
"""Incremental daily FT8 statistics by DXCC entity and callsign.

Daily records provide exact distinct-callsign counts for arbitrary
weekly and monthly UTC date ranges without double-counting stations.
"""

import hashlib
import sqlite3
from pathlib import Path

from ft8_country import CTY_FILE, CountryDatabase
from ft8_country_stats import sender

ROOT = Path(__file__).resolve().parent
DB = ROOT / "ft8.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ft8_country_daily (
    day_utc TEXT NOT NULL,
    country TEXT NOT NULL,
    callsign TEXT NOT NULL,
    rx_count INTEGER NOT NULL,
    snr_sum INTEGER NOT NULL,
    snr_count INTEGER NOT NULL,
    PRIMARY KEY (day_utc, country, callsign)
);

CREATE INDEX IF NOT EXISTS idx_ft8_country_daily_country
    ON ft8_country_daily(country, day_utc);

CREATE TABLE IF NOT EXISTS ft8_country_daily_progress (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    last_raw_id INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    unclassified INTEGER NOT NULL
);
"""


def fingerprint():
    """Invalidate aggregate when country data or parsing rules change."""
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
        db.executescript(SCHEMA)

        # Aggregate data and checkpoint must commit atomically.
        db.execute("BEGIN IMMEDIATE")

        progress = db.execute("""
            SELECT last_raw_id, fingerprint, unclassified
            FROM ft8_country_daily_progress
            WHERE id = 1
        """).fetchone()

        rebuild = progress is None or progress[1] != reference

        if rebuild:
            db.execute("DELETE FROM ft8_country_daily")
            checkpoint = 0
            unclassified = 0
        else:
            checkpoint = progress[0]
            unclassified = progress[2]

        processed = 0
        classified = 0
        last_id = checkpoint

        # Collect increments per day, entity and callsign in memory
        # before applying them to SQLite.
        increments = {}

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

            if not country or not timestamp:
                unclassified += 1
                continue

            day = timestamp[:10]
            key = (day, country, call)

            if key not in increments:
                increments[key] = [0, 0, 0]

            entry = increments[key]
            entry[0] += 1

            if snr is not None:
                entry[1] += snr
                entry[2] += 1

            classified += 1

        db.executemany("""
            INSERT INTO ft8_country_daily
                (day_utc, country, callsign,
                 rx_count, snr_sum, snr_count)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(day_utc, country, callsign)
            DO UPDATE SET
                rx_count = rx_count + excluded.rx_count,
                snr_sum = snr_sum + excluded.snr_sum,
                snr_count = snr_count + excluded.snr_count
        """, [
            (*key, *values)
            for key, values in increments.items()
        ])

        db.execute("""
            INSERT INTO ft8_country_daily_progress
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
    print("Aktualisierte Tages-/Rufzeichen-Kombinationen:",
          len(increments))
    print("Letzte Raw-ID:", last_id)


if __name__ == "__main__":
    aggregate()
