#!/usr/bin/env python3
"""Incremental, transaction-safe FT8 reception aggregation."""

import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).with_name("ft8.sqlite")

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS ft8_agg_15m ("
    "bucket_utc TEXT PRIMARY KEY, "
    "rx_count INTEGER NOT NULL, "
    "snr_sum INTEGER NOT NULL, "
    "snr_min INTEGER NOT NULL, "
    "snr_max INTEGER NOT NULL);"
    "CREATE TABLE IF NOT EXISTS ft8_agg_progress ("
    "name TEXT PRIMARY KEY, "
    "last_raw_id INTEGER NOT NULL);"
)


def aggregate():
    # Keep aggregation and checkpoint updates in one transaction.
    with sqlite3.connect(DB, timeout=20) as db:
        # Initialize schema before starting the aggregation transaction.
        db.executescript(SCHEMA)
        # Lock for writing; aggregation and checkpoint commit together.
        db.execute("BEGIN IMMEDIATE")

        row = db.execute(
            "SELECT last_raw_id FROM ft8_agg_progress "
            "WHERE name = ?", ("15m",)
        ).fetchone()
        checkpoint = row[0] if row else 0

        # Process each decoded record only once.
        records = db.execute(
            "SELECT raw_id, timestamp_utc, snr_db, direction, "
            "parse_error FROM ft8_decoded "
            "WHERE raw_id > ? ORDER BY raw_id",
            (checkpoint,)
        ).fetchall()

        buckets = defaultdict(list)
        last_id = checkpoint
        accepted = 0

        for raw_id, stamp, snr, direction, error in records:
            last_id = raw_id
            if direction != "Rx" or error is not None or snr is None:
                continue

            # Normalize reception time to a 15-minute UTC bucket.
            dt = datetime.fromisoformat(stamp).astimezone(timezone.utc)
            dt = dt.replace(
                minute=(dt.minute // 15) * 15,
                second=0, microsecond=0
            )
            buckets[dt.isoformat()].append(snr)
            accepted += 1

        # Merge new observations into the existing time buckets.
        for bucket, values in buckets.items():
            db.execute(
                "INSERT INTO ft8_agg_15m "
                "(bucket_utc, rx_count, snr_sum, snr_min, snr_max) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(bucket_utc) DO UPDATE SET "
                "rx_count = rx_count + excluded.rx_count, "
                "snr_sum = snr_sum + excluded.snr_sum, "
                "snr_min = MIN(snr_min, excluded.snr_min), "
                "snr_max = MAX(snr_max, excluded.snr_max)",
                (bucket, len(values), sum(values),
                 min(values), max(values))
            )

        db.execute(
            "INSERT INTO ft8_agg_progress (name, last_raw_id) "
            "VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET "
            "last_raw_id = excluded.last_raw_id",
            ("15m", last_id)
        )

    print("Neue FT8-Empfangsdatensätze:", accepted)
    print("Aktualisierte Zeitintervalle:", len(buckets))
    print("Letzte verarbeitete Raw-ID:", last_id)


if __name__ == "__main__":
    aggregate()
