#!/usr/bin/env python3
"""Publish consistent, retained DXCC period snapshots via MQTT."""

import argparse
import hashlib
import json
import subprocess
import uuid

from ft8_country_period_mqtt import (
    TOPIC_BASE, MAX_PAYLOAD, collect, encode, periods,
)
import sqlite3
from ft8_country_period_mqtt import DB

from ft8_config import BROKER, PORT


def mqtt_publish(topic, payload):
    subprocess.run(
        [
            "mosquitto_pub",
            "-h", BROKER,
            "-p", str(PORT),
            "-t", topic,
            "-m", payload.decode("utf-8"),
            "-q", "1",
            "-r",
        ],
        check=True,
        timeout=10,
    )


def current_slot(period):
    """Read the retained manifest to determine the inactive slot."""
    topic = f"{TOPIC_BASE}/{period}/manifest"

    result = subprocess.run(
        [
            "mosquitto_sub",
            "-h", BROKER,
            "-p", str(PORT),
            "-t", topic,
            "-C", "1",
            "-W", "2",
        ],
        capture_output=True,
        timeout=6,
    )

    if result.returncode == 27:
        return None

    result.check_returncode()

    manifest = json.loads(result.stdout)
    slot = manifest.get("slot")

    if slot not in ("a", "b"):
        raise ValueError("Invalid retained MQTT manifest")

    return slot


def make_chunks(period, start, end, countries, snapshot):
    """Build size-bounded chunks with an explicit snapshot identifier."""
    chunks = []
    current = []

    def package(items, index):
        return {
            "snapshot": snapshot,
            "period": period,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "index": index,
            "countries": items,
        }

    for country in countries:
        candidate = package(current + [country], len(chunks))

        if len(encode(candidate)) > MAX_PAYLOAD:
            if not current:
                raise ValueError("Single country exceeds payload limit")
            chunks.append(package(current, len(chunks)))
            current = [country]
        else:
            current.append(country)

    if current or not chunks:
        chunks.append(package(current, len(chunks)))

    assert sum(len(c["countries"]) for c in chunks) == len(countries)
    assert all(len(encode(c)) <= MAX_PAYLOAD for c in chunks)

    return chunks


def prepare():
    """Read all periods from one consistent SQLite snapshot."""
    result = {}

    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as db:
        db.execute("BEGIN")

        for period, (start, end) in periods().items():
            countries = collect(db, start, end)
            snapshot = uuid.uuid4().hex
            chunks = make_chunks(
                period, start, end, countries, snapshot
            )
            encoded = [encode(chunk) for chunk in chunks]

            result[period] = {
                "snapshot": snapshot,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "countries": len(countries),
                "rx": sum(row["rx"] for row in countries),
                "chunks": encoded,
                "sha256": hashlib.sha256(b"".join(encoded)).hexdigest(),
            }

    return result


def publish_period(period, data):
    active = current_slot(period)
    inactive = "b" if active == "a" else "a"

    # Publish the complete inactive buffer first.
    for index, payload in enumerate(data["chunks"]):
        topic = f"{TOPIC_BASE}/{period}/{inactive}/{index}"
        mqtt_publish(topic, payload)

    # Switching the manifest makes the new snapshot authoritative.
    manifest = {
        "snapshot": data["snapshot"],
        "slot": inactive,
        "chunks": len(data["chunks"]),
        "countries": data["countries"],
        "rx": data["rx"],
        "start": data["start"],
        "end": data["end"],
        "sha256": data["sha256"],
    }

    mqtt_publish(
        f"{TOPIC_BASE}/{period}/manifest",
        encode(manifest),
    )

    print(f"{period}: Slot {inactive} veröffentlicht")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Publish retained MQTT snapshots",
    )
    args = parser.parse_args()

    data = prepare()

    for period, item in data.items():
        print(
            f"{period:5}: "
            f"{item['countries']:3} Gebiete, "
            f"{item['rx']:6} Telegramme, "
            f"{len(item['chunks'])} Paket(e), "
            f"SHA256={item['sha256'][:16]}..."
        )

        if args.publish:
            publish_period(period, item)

    if not args.publish:
        print("Trockenlauf erfolgreich. MQTT unverändert.")


if __name__ == "__main__":
    main()
