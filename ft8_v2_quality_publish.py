#!/usr/bin/env python3
"""Publish FT8 V2 processing quality statistics."""

import argparse
import sqlite3

from pathlib import Path

from ft8_config import CONFIG, ROOT
from ft8_v2_quality import collect_quality
from ft8_v2_publish import encode, TOPIC_BASE, MAX_PAYLOAD
from ft8_v2_mqtt import MQTTTransport
from ft8_v2_lock import publisher_lock

VERSION = "0.1.0"
CFG = CONFIG["mqtt_v2"]
STATE_TOPIC = f"{TOPIC_BASE}/quality/state"


def prepare_quality():
    db = (
        ROOT / Path(
            CONFIG["raw_logging"]["database"]
        ).expanduser()
    ).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("V1 database protected.")

    with sqlite3.connect(
        db.as_uri() + "?mode=ro",
        uri=True,
        timeout=30,
    ) as con:
        con.execute("BEGIN")
        quality = collect_quality(con)

    payload = encode(quality)

    if len(payload) > MAX_PAYLOAD:
        raise ValueError("Quality payload exceeds MQTT limit")

    return payload


def publish_quality(transport):
    payload = prepare_quality()

    transport.publish(
        STATE_TOPIC,
        payload,
        retain=True,
    )

    return len(payload)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--publish",
        action="store_true",
    )

    args = parser.parse_args()

    if TOPIC_BASE != "sdrangel/ft8/v2":
        raise SystemExit("Unexpected MQTT namespace.")

    if args.publish and not CFG["enabled"]:
        raise SystemExit("MQTT V2 publishing disabled.")

    with publisher_lock():
        if args.publish:
            with MQTTTransport() as transport:
                size = publish_quality(transport)

            print("Quality publication: OK")
        else:
            payload = prepare_quality()
            size = len(payload)

            print(payload.decode("utf-8"))
            print("Dry run complete. MQTT unchanged.")

        print(f"Quality publisher: {VERSION}")
        print(f"State topic: {STATE_TOPIC}")
        print(f"Payload bytes: {size}")
        print(f"Maximum payload: {MAX_PAYLOAD}")
        print("Payload size validation: OK")


if __name__ == "__main__":
    main()
