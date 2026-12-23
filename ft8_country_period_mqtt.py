#!/usr/bin/env python3
"""Build bounded MQTT payloads for FT8 DXCC period statistics."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import re

from collections import Counter
from functools import lru_cache

from ft8_config import CONFIG, ROOT
from ft8_country import CountryDatabase
from ft8_v2_decode import DECODER_VERSION


DB = (
    ROOT / Path(CONFIG["raw_logging"]["database"]).expanduser()
).resolve()


@lru_cache(maxsize=1)
def country_database():
    """Load the local CTY.DAT database once per process."""
    return CountryDatabase()


@lru_cache(maxsize=65536)
def resolve_country(call):
    """Resolve a plausible sender callsign to its CTY entity."""
    if not call or not re.fullmatch(r"[A-Z0-9/]+", call):
        return None

    if not any(c.isdigit() for c in call):
        return None

    if not any(c.isalpha() for c in call):
        return None

    return country_database().lookup(call)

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
    """Aggregate historical and native FT8 senders by CTY entity."""
    if db.execute("PRAGMA user_version").fetchone()[0] != 4:
        raise RuntimeError("Expected database schema 4")

    rows = db.execute("""
        SELECT UPPER(TRIM(d.call2)), COUNT(*)
        FROM raw_telegrams r
        JOIN decoded_telegrams d
          ON d.telegram_id = r.telegram_id
        WHERE r.timestamp_utc >= ?
          AND r.timestamp_utc < ?
          AND r.mode = 'FT8'
          AND r.disposition = 'accepted'
          AND (
              (
                  r.schema_version = 1
                  AND d.decoder_version = 'legacy-v1'
              )
              OR
              (
                  r.schema_version >= 2
                  AND r.crc_valid = 1
                  AND d.decoder_version = ?
              )
          )
        GROUP BY UPPER(TRIM(d.call2))
    """, (
        start.isoformat() + "T00:00:00.000Z",
        end.isoformat() + "T00:00:00.000Z",
        DECODER_VERSION,
    ))

    receptions = Counter()
    callsigns = Counter()

    for call, count in rows:
        country = resolve_country(call)
        if country:
            receptions[country] += count
            callsigns[country] += 1

    return [
        {
            "country": country,
            "rx": count,
            "calls": callsigns[country],
        }
        for country, count in sorted(
            receptions.items(),
            key=lambda item: (-item[1], item[0]),
        )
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
