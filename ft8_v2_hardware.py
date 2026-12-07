#!/usr/bin/env python3
"""Receiver and antenna registration for FT8 Analytics V2."""

import math
import sqlite3

from pathlib import Path
from ft8_config import CONFIG, ROOT


def validate_hardware(config):
    stations = config.get("stations", {})
    receivers = config.get("receivers", {})
    antennas = config.get("antennas", {})

    for receiver_id, receiver in receivers.items():
        if receiver["station_id"] not in stations:
            raise ValueError(
                f"Unknown station for receiver {receiver_id}"
            )

    for antenna_id, antenna in antennas.items():
        lat = antenna["latitude"]
        lon = antenna["longitude"]

        if not math.isfinite(lat) or not -90 <= lat <= 90:
            raise ValueError(
                f"Invalid latitude for {antenna_id}"
            )

        if not math.isfinite(lon) or not -180 <= lon <= 180:
            raise ValueError(
                f"Invalid longitude for {antenna_id}"
            )

    for station_id, channels in config.get(
        "channel_mapping", {}
    ).items():

        if station_id not in stations:
            raise ValueError(f"Unknown station: {station_id}")

        for channel, mapping in channels.items():
            receiver_id = mapping["receiver_id"]
            antenna_id = mapping["antenna_id"]

            if receiver_id not in receivers:
                raise ValueError(
                    f"Unknown receiver: {receiver_id}"
                )

            if antenna_id not in antennas:
                raise ValueError(
                    f"Unknown antenna: {antenna_id}"
                )

            if receivers[receiver_id]["station_id"] != station_id:
                raise ValueError(
                    f"Station mismatch: {station_id}/{channel}"
                )


def register_hardware(con, config):
    validate_hardware(config)

    for receiver_id, receiver in config.get(
        "receivers", {}
    ).items():

        con.execute("""
            INSERT INTO receivers (
                receiver_id, manufacturer, model,
                serial_number, station_id, description
            )
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(receiver_id) DO NOTHING
        """, (
            receiver_id,
            receiver.get("manufacturer") or None,
            receiver.get("model"),
            receiver.get("serial_number") or None,
            receiver["station_id"],
            receiver.get("description")
        ))

    for antenna_id, antenna in config.get(
        "antennas", {}
    ).items():

        con.execute("""
            INSERT INTO antennas (
                antenna_id, manufacturer, model,
                antenna_type, latitude, longitude,
                description
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(antenna_id) DO NOTHING
        """, (
            antenna_id,
            antenna.get("manufacturer") or None,
            antenna.get("model"),
            antenna.get("antenna_type"),
            antenna["latitude"],
            antenna["longitude"],
            antenna.get("description")
        ))


def resolve_hardware(config, station_id, channel):
    mapping = (
        config.get("channel_mapping", {})
        .get(station_id, {})
        .get(channel)
    )

    if mapping is None:
        return None, None

    return mapping["receiver_id"], mapping["antenna_id"]


def main():
    db = (
        ROOT / Path(
            CONFIG["raw_logging"]["database"]
        ).expanduser()
    ).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("V1 database protected.")

    with sqlite3.connect(
        db.as_uri() + "?mode=rw",
        uri=True,
        timeout=30
    ) as con:

        con.execute("PRAGMA foreign_keys=ON")

        if con.execute(
            "PRAGMA user_version"
        ).fetchone()[0] != 2:
            raise RuntimeError("Unexpected database version")

        con.execute("BEGIN IMMEDIATE")

        register_hardware(con, CONFIG)

        assert not con.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        con.commit()

        for table in ("receivers", "antennas"):
            print(f"\n=== {table.upper()} ===")

            for row in con.execute(f"SELECT * FROM {table}"):
                print(row)

        print("\n=== CHANNEL MAPPING ===")

        for station, channels in CONFIG.get(
            "channel_mapping", {}
        ).items():

            for channel in channels:
                receiver, antenna = resolve_hardware(
                    CONFIG, station, channel
                )

                print(station, channel, receiver, antenna)

        print("\nIntegrity:",
              con.execute(
                  "PRAGMA integrity_check"
              ).fetchone()[0])

        print("Foreign keys: OK")
        print("Hardware registration: OK")


if __name__ == "__main__":
    main()
