#!/usr/bin/env python3
"""Receiver and antenna registration for FT8 Analytics V2."""

import math
import sqlite3
from datetime import datetime, timezone

from pathlib import Path
from ft8_config import CONFIG, ROOT


def parse_utc(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Timezone required")
    return dt.astimezone(timezone.utc)


def within_period(timestamp, period):
    start = parse_utc(period["valid_from_utc"])
    end = period.get("valid_until_utc")
    return timestamp >= start and (
        end is None or timestamp < parse_utc(end)
    )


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


    identities = set()

    for receiver_id, receiver in receivers.items():
        hw = receiver.get("hardware_type") or ""
        serial = receiver.get("serial_number") or ""

        if bool(hw) != bool(serial):
            raise ValueError(
                f"Incomplete hardware identity: {receiver_id}"
            )

        if hw and serial:
            identity = (receiver["station_id"], hw, serial)

            if identity in identities:
                raise ValueError(
                    f"Duplicate hardware identity: {receiver_id}"
                )

            identities.add(identity)

        assignments = []

        for assignment in receiver.get("antenna_assignments", []):
            if assignment["antenna_id"] not in antennas:
                raise ValueError("Unknown assigned antenna")

            start = parse_utc(assignment["valid_from_utc"])
            end_value = assignment.get("valid_until_utc")
            end = parse_utc(end_value) if end_value else None

            if end is not None and end <= start:
                raise ValueError("Invalid antenna validity period")

            assignments.append((start, end))

        assignments.sort(key=lambda item: item[0])

        for previous, current in zip(assignments, assignments[1:]):
            if previous[1] is None or current[0] < previous[1]:
                raise ValueError("Overlapping antenna assignments")

    for channels in config.get("channel_mapping", {}).values():
        for mapping in channels.values():
            keys = (
                "valid_from_utc",
                "valid_until_utc",
                "source_files"
            )

            if any(key in mapping for key in keys):
                if not all(key in mapping for key in keys):
                    raise ValueError("Incomplete legacy mapping")

                if parse_utc(mapping["valid_until_utc"]) <= parse_utc(
                    mapping["valid_from_utc"]
                ):
                    raise ValueError("Invalid legacy validity period")

                files = mapping["source_files"]

                if not isinstance(files, list) or not files:
                    raise ValueError("Legacy source files required")

                if any(
                    not isinstance(name, str)
                    or not name
                    or Path(name).name != name
                    for name in files
                ):
                    raise ValueError("Invalid legacy source filename")


def register_hardware(con, config):
    validate_hardware(config)

    for receiver_id, receiver in config.get(
        "receivers", {}
    ).items():

        con.execute("""
            INSERT INTO receivers (
                receiver_id, manufacturer, model,
                serial_number, station_id, description, hardware_type
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(receiver_id) DO NOTHING
        """, (
            receiver_id,
            receiver.get("manufacturer") or None,
            receiver.get("model"),
            receiver.get("serial_number") or None,
            receiver["station_id"],
            receiver.get("description"),
            receiver.get("hardware_type") or None
        ))

        stored = con.execute("""
            SELECT station_id, hardware_type, serial_number
            FROM receivers WHERE receiver_id = ?
        """, (receiver_id,)).fetchone()

        configured = (
            receiver["station_id"],
            receiver.get("hardware_type") or None,
            receiver.get("serial_number") or None
        )

        for old, new in zip(stored, configured):
            if old and new and old != new:
                raise ValueError(
                    f"Receiver identity conflict: {receiver_id}"
                )

        con.execute("""
            UPDATE receivers
            SET hardware_type = COALESCE(
                    NULLIF(hardware_type, ''), ?
                ),
                serial_number = COALESCE(
                    NULLIF(serial_number, ''), ?
                )
            WHERE receiver_id = ?
        """, (
            configured[1], configured[2], receiver_id
        ))

        if configured[1] and configured[2]:
            duplicate = con.execute("""
                SELECT receiver_id FROM receivers
                WHERE station_id = ?
                  AND hardware_type = ?
                  AND serial_number = ?
                  AND receiver_id != ?
            """, (*configured, receiver_id)).fetchone()

            if duplicate:
                raise ValueError("Duplicate stored hardware identity")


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


def resolve_hardware(
    config,
    station_id,
    channel,
    *,
    schema_version=2,
    timestamp=None,
    hardware_type=None,
    hardware_serial=None,
    source_file=None
):
    try:
        ts = parse_utc(timestamp)
    except (ValueError, TypeError):
        return None, None

    if schema_version == 3:
        if not hardware_type or not hardware_serial:
            return None, None

        matches = [
            (receiver_id, receiver)
            for receiver_id, receiver
            in config.get("receivers", {}).items()
            if receiver["station_id"] == station_id
            and receiver.get("hardware_type") == hardware_type
            and receiver.get("serial_number") == hardware_serial
        ]

        if len(matches) != 1:
            return None, None

        receiver_id, receiver = matches[0]

        antennas = [
            assignment["antenna_id"]
            for assignment in receiver.get("antenna_assignments", [])
            if within_period(ts, assignment)
        ]

        return (
            receiver_id,
            antennas[0] if len(antennas) == 1 else None
        )

    if schema_version != 2:
        return None, None

    if hardware_type is not None or hardware_serial is not None:
        return None, None

    mapping = (
        config.get("channel_mapping", {})
        .get(station_id, {})
        .get(channel)
    )

    if not mapping:
        return None, None

    if not all(
        key in mapping for key in (
            "valid_from_utc",
            "valid_until_utc",
            "source_files"
        )
    ):
        return None, None

    if source_file not in mapping["source_files"]:
        return None, None

    if not within_period(ts, mapping):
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
        ).fetchone()[0] not in (3, 4):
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
                mapping = channels[channel]
                receiver = mapping["receiver_id"]
                antenna = mapping["antenna_id"]

                print(station, channel, receiver, antenna)

        print("\nIntegrity:",
              con.execute(
                  "PRAGMA integrity_check"
              ).fetchone()[0])

        print("Foreign keys: OK")
        print("Hardware registration: OK")


if __name__ == "__main__":
    main()
