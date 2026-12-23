#!/usr/bin/env python3
"""Prepare consolidated FT8 reception statistics for MQTT/Home Assistant."""

import json
import sqlite3

from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ft8_config import CONFIG, ROOT
from ft8_v2_decode import DECODER_VERSION


DB = (
    ROOT / Path(CONFIG["raw_logging"]["database"]).expanduser()
).resolve()


def collect_stats(now=None):
    """Collect accepted historical and native FT8 receptions in UTC."""
    if now is None:
        now = datetime.now(timezone.utc)

    if now.tzinfo is None:
        raise ValueError("Timezone-aware reference required")

    now = now.astimezone(timezone.utc)

    current = now.replace(
        minute=(now.minute // 15) * 15,
        second=0,
        microsecond=0,
    )
    previous = current - timedelta(minutes=15)
    midnight = now.replace(
        hour=0, minute=0, second=0, microsecond=0
    )

    def utc_text(value):
        return value.isoformat(
            timespec="milliseconds"
        ).replace("+00:00", "Z")

    if DB == (ROOT / "ft8.sqlite").resolve():
        raise ValueError("V1 database protected")

    with closing(sqlite3.connect(
        DB.as_uri() + "?mode=ro",
        uri=True,
        timeout=30,
    )) as con:
        con.execute("BEGIN")

        if con.execute("PRAGMA user_version").fetchone()[0] != 4:
            raise RuntimeError("Expected database schema 4")

        total, today, avg_snr, current_rx, previous_rx = con.execute(
            """
            SELECT COUNT(*),
                   COUNT(*) FILTER (
                       WHERE timestamp_utc >= :midnight
                   ),
                   AVG(snr_db) FILTER (
                       WHERE timestamp_utc >= :midnight
                   ),
                   COUNT(*) FILTER (
                       WHERE timestamp_utc >= :current
                   ),
                   COUNT(*) FILTER (
                       WHERE timestamp_utc >= :previous
                         AND timestamp_utc < :current
                   )
            FROM raw_telegrams
            WHERE mode = 'FT8'
              AND disposition = 'accepted'
              AND (schema_version = 1 OR crc_valid = 1)
              AND timestamp_utc <= :now
            """,
            {
                "midnight": utc_text(midnight),
                "current": utc_text(current),
                "previous": utc_text(previous),
                "now": utc_text(now),
            },
        ).fetchone()

        latest = con.execute(
            """
            SELECT r.timestamp_utc, d.message_text
            FROM raw_telegrams r
            JOIN decoded_telegrams d USING (telegram_id)
            WHERE r.mode = 'FT8'
              AND r.disposition = 'accepted'
              AND r.timestamp_utc <= ?
              AND (
                  (r.schema_version = 1
                   AND d.decoder_version = 'legacy-v1')
                  OR
                  (r.schema_version >= 2
                   AND r.crc_valid = 1
                   AND d.decoder_version = ?)
              )
            ORDER BY r.timestamp_utc DESC, r.telegram_id DESC
            LIMIT 1
            """,
            (utc_text(now), DECODER_VERSION),
        ).fetchone()

    return {
        "total_rx": total,
        "today_rx": today,
        "rx_15m_current": current_rx,
        "rx_15m_last": previous_rx,
        "rx_15m_last_bucket_utc": previous.isoformat(),
        "today_avg_snr": round(avg_snr, 1)
        if avg_snr is not None else None,
        "last_message": latest[1] if latest else None,
        "last_rx_utc": latest[0] if latest else None,
    }


if __name__ == "__main__":
    print(json.dumps(collect_stats(), ensure_ascii=False, indent=2))
