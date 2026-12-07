#!/usr/bin/env python3
"""Calculate FT8 reception statistics by CTY.DAT entity."""

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

from ft8_country import CountryDatabase

DB = Path(__file__).with_name("ft8.sqlite")


def valid_call(value):
    """Perform basic syntax checks on a decoded callsign."""
    return (
        bool(value)
        and all(c.isalnum() or c == "/" for c in value)
        and any(c.isalpha() for c in value)
        and any(c.isdigit() for c in value)
        and not value.startswith("/")
        and not value.endswith("/")
    )


def sender(message):
    """Extract the transmitting callsign from common FT8 messages."""
    words = message.strip().upper().split()

    if not words:
        return None

    if words[0] == "CQ":
        if len(words) == 2:
            candidate = words[1]
        elif len(words) == 3:
            candidate = words[1] if valid_call(words[1]) else words[2]
        elif len(words) == 4:
            candidate = words[2]
        else:
            return None
    elif len(words) in (2, 3):
        candidate = words[1]
    else:
        return None

    return candidate if valid_call(candidate) else None


def collect_country_stats():
    """Read reception data and group it by CTY.DAT entity."""
    cty = CountryDatabase()
    countries = defaultdict(lambda: {
        "telegrams": 0,
        "stations": set(),
        "snr_sum": 0,
        "snr_count": 0,
        "last_rx_utc": None,
    })

    total = 0
    unclassified = 0

    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as db:
        rows = db.execute("""
            SELECT timestamp_utc, message, snr_db
            FROM ft8_decoded
            WHERE direction = 'Rx'
              AND parse_error IS NULL
              AND message IS NOT NULL
        """)

        for timestamp, message, snr in rows:
            total += 1
            call = sender(message)
            country = cty.lookup(call) if call else None

            if not country:
                unclassified += 1
                continue

            entry = countries[country]
            entry["telegrams"] += 1
            entry["stations"].add(call)

            if snr is not None:
                entry["snr_sum"] += snr
                entry["snr_count"] += 1

            if timestamp and (
                entry["last_rx_utc"] is None
                or timestamp > entry["last_rx_utc"]
            ):
                entry["last_rx_utc"] = timestamp

    result = []

    for country, entry in countries.items():
        average = (
            round(entry["snr_sum"] / entry["snr_count"], 1)
            if entry["snr_count"] else None
        )

        result.append({
            "country": country,
            "telegrams": entry["telegrams"],
            "stations": len(entry["stations"]),
            "avg_snr": average,
            "last_rx_utc": entry["last_rx_utc"],
        })

    result.sort(key=lambda item: item["telegrams"], reverse=True)

    return {
        "total": total,
        "classified": total - unclassified,
        "unclassified": unclassified,
        "countries": result,
    }


if __name__ == "__main__":
    result = collect_country_stats()

    print("Telegramme:", result["total"])
    print("Zugeordnet:", result["classified"])
    print("Nicht zugeordnet:", result["unclassified"])
    print("DXCC-Gebiete:", len(result["countries"]))

    print("\nTop 20 DXCC-Gebiete:\n")
    print(
        f"{'Land':30} {'Telegramme':>10} "
        f"{'Stationen':>10} {'Ø SNR':>8}"
    )
    print("-" * 64)

    for item in result["countries"][:20]:
        snr = (
            f"{item['avg_snr']:.1f}"
            if item["avg_snr"] is not None else "-"
        )
        print(
            f"{item['country'][:30]:30} "
            f"{item['telegrams']:10} "
            f"{item['stations']:10} "
            f"{snr:>8}"
        )
