#!/usr/bin/env python3
"""Prepare SDRangel FT8 reception statistics for MQTT/Home Assistant."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB = Path(__file__).with_name("ft8.sqlite")


def collect_stats():
    # Use UTC consistently with the SDRangel log timestamps.
    today = datetime.now(timezone.utc).date().isoformat()

    # Read the existing archive without modifying reception records.
    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as con:
        total, today_count, avg_snr = con.execute(
            """SELECT COUNT(*),
                      COUNT(CASE WHEN substr(timestamp_utc, 1, 10) = ? THEN 1 END),
                      AVG(CASE WHEN substr(timestamp_utc, 1, 10) = ?
                                   THEN snr_db END)
               FROM ft8_decoded
               WHERE direction = 'Rx' AND parse_error IS NULL""",
            (today, today)
        ).fetchone()

        # Read the current and last completed 15-minute UTC buckets.
        now = datetime.now(timezone.utc)
        current_bucket = now.replace(
            minute=(now.minute // 15) * 15,
            second=0,
            microsecond=0,
        )
        previous_bucket = current_bucket - timedelta(minutes=15)

        interval_rows = dict(con.execute(
            """SELECT bucket_utc, rx_count
               FROM ft8_agg_15m
               WHERE bucket_utc IN (?, ?)""",
            (current_bucket.isoformat(), previous_bucket.isoformat()),
        ).fetchall())

        # Use the archive ID to identify the most recently imported reception.
        latest = con.execute(
            """SELECT timestamp_utc, message
               FROM ft8_decoded
               WHERE direction = 'Rx' AND parse_error IS NULL
               ORDER BY raw_id DESC LIMIT 1"""
        ).fetchone()

    return {
        "total_rx": total,
        "today_rx": today_count,
        "rx_15m_current": interval_rows.get(current_bucket.isoformat(), 0),
        "rx_15m_last": interval_rows.get(previous_bucket.isoformat(), 0),
        "rx_15m_last_bucket_utc": previous_bucket.isoformat(),
        "today_avg_snr": round(avg_snr, 1) if avg_snr is not None else None,
        "last_message": latest[1] if latest else None,
        "last_rx_utc": latest[0] if latest else None,
    }


if __name__ == "__main__":
    print(json.dumps(collect_stats(), ensure_ascii=False, indent=2))
