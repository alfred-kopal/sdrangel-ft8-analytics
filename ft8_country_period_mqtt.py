#!/usr/bin/env python3
"""Build bounded MQTT payloads for FT8 DXCC period statistics."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB = Path(__file__).with_name("ft8.sqlite")
MAX_PAYLOAD = 4096
from ft8_config import TOPIC_BASE as MQTT_TOPIC_BASE
TOPIC_BASE = f"{MQTT_TOPIC_BASE}/countries"


def encode(value):
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")


def periods(now=None):
    today = (now or datetime.now(timezone.utc)).date()
    monday = today - timedelta(days=today.weekday())
    month = today.replace(day=1)
    next_month = (month.replace(day=28) +
                  timedelta(days=4)).replace(day=1)

    return {
        "day": (today, today + timedelta(days=1)),
        "week": (monday, monday + timedelta(days=7)),
        "month": (month, next_month),
    }


def collect(db, start, end):
    rows = db.execute("""
        SELECT country, SUM(rx_count), COUNT(DISTINCT callsign)
        FROM ft8_country_daily
        WHERE day_utc >= ? AND day_utc < ?
        GROUP BY country
        ORDER BY SUM(rx_count) DESC, country
    """, (start.isoformat(), end.isoformat())).fetchall()

    return [
        {"country": country, "rx": rx, "calls": calls}
        for country, rx, calls in rows
    ]


def split_payload(period, start, end, countries):
    """Split without dropping countries or exceeding MQTT payload size."""
    chunks = []
    current = []

    def package(items, index):
        return {
            "period": period,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "index": index,
            "countries": items,
        }

    for country in countries:
        candidate = current + [country]
        if len(encode(package(candidate, len(chunks)))) > MAX_PAYLOAD:
            if not current:
                raise ValueError("Single DXCC entry exceeds payload limit")
            chunks.append(package(current, len(chunks)))
            current = [country]
        else:
            current = candidate

    if current or not chunks:
        chunks.append(package(current, len(chunks)))

    for chunk in chunks:
        if len(encode(chunk)) > MAX_PAYLOAD:
            raise ValueError("MQTT payload exceeds configured limit")

    if sum(len(chunk["countries"]) for chunk in chunks) != len(countries):
        raise AssertionError("DXCC entries lost during chunking")

    return chunks


def build_messages(now=None):
    result = {}

    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as db:
        for period, (start, end) in periods(now).items():
            countries = collect(db, start, end)
            chunks = split_payload(period, start, end, countries)

            result[period] = {
                "chunks": chunks,
                "total_countries": len(countries),
                "total_rx": sum(row["rx"] for row in countries),
            }

    return result


if __name__ == "__main__":
    result = build_messages()

    for period, data in result.items():
        print(
            f"{period:5}: "
            f"{data['total_countries']:3} DXCC-Gebiete, "
            f"{data['total_rx']:6} Telegramme, "
            f"{len(data['chunks'])} MQTT-Paket(e)"
        )

        for index, chunk in enumerate(data["chunks"]):
            print(
                f"  {TOPIC_BASE}/{period}/{index}: "
                f"{len(encode(chunk))} Bytes, "
                f"{len(chunk['countries'])} Gebiete"
            )

    print("\nMQTT-Paketgrößenprüfung: OK")
