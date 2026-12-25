#!/usr/bin/env python3
"""Geographic reception aggregation for FT8 Analytics V2."""

import json
import sqlite3

from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from functools import lru_cache

from ft8_config import CONFIG, ROOT
from ft8_v2_decode import DECODER_VERSION
from ft8_v2_geo import (
    GEO_VERSION,
    decode_locator,
    locator_distance_bounds,
)

AGGREGATE_VERSION = "0.2.1"

PERIODS = {
    "1h": timedelta(hours=1),
    "24h": timedelta(hours=24),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
    "all": None,
}


@lru_cache(maxsize=16384)
def geometry(latitude, longitude, locator):
    result = decode_locator(locator)

    result.update(
        locator_distance_bounds(
            latitude, longitude, locator
        )
    )

    return result



DISTANCE_CLASSES = (
    (0, 100),
    (100, 500),
    (500, 1000),
    (1000, 2000),
    (2000, 3000),
    (3000, 5000),
    (5000, 10000),
    (10000, 21000),
)

DIRECTIONS = (
    "N", "NNE", "NE", "ENE",
    "E", "ESE", "SE", "SSE",
    "S", "SSW", "SW", "WSW",
    "W", "WNW", "NW", "NNW",
)


def distribution_entry(records, total):
    receptions = sum(r["receptions"] for r in records)
    snr_samples = sum(r["snr_samples"] for r in records)

    average_snr = (
        sum(
            r["avg_snr_db"] * r["snr_samples"]
            for r in records
            if r["snr_samples"]
        ) / snr_samples
        if snr_samples else None
    )

    return {
        "receptions": receptions,
        "locator_count": len(records),
        "percentage": 100 * receptions / max(total, 1),
        "snr_samples": snr_samples,
        "avg_snr_db": average_snr,
    }


def distance_distribution(records):
    total = sum(r["receptions"] for r in records)
    result = []

    for lower, upper in DISTANCE_CLASSES:
        selected = [
            r for r in records
            if lower <= r["center_distance_km"] < upper
        ]

        entry = distribution_entry(selected, total)

        entry.update(
            min_km=lower,
            max_km=upper,
        )

        result.append(entry)

    assert sum(r["receptions"] for r in result) == total

    return result


def bearing_distribution(records):
    total = sum(r["receptions"] for r in records)
    sectors = [[] for _ in DIRECTIONS]
    undefined = []

    for record in records:
        bearing = record["bearing_deg"]

        if bearing is None:
            undefined.append(record)
            continue

        index = int(((bearing + 11.25) % 360) / 22.5)
        sectors[index].append(record)

    result = []

    for index, direction in enumerate(DIRECTIONS):
        entry = distribution_entry(sectors[index], total)

        entry.update(
            direction=direction,
            center_deg=index * 22.5,
            start_deg=(index * 22.5 - 11.25) % 360,
            end_deg=(index * 22.5 + 11.25) % 360,
        )

        result.append(entry)

    unknown = distribution_entry(undefined, total)

    assert (
        sum(r["receptions"] for r in result)
        + unknown["receptions"]
        == total
    )

    return {
        "sectors": result,
        "undefined": unknown,
    }


def selftest_distributions():
    records = [
        {
            "center_distance_km": 100,
            "bearing_deg": 359.9,
            "receptions": 3,
            "snr_samples": 3,
            "avg_snr_db": -10,
        },
        {
            "center_distance_km": 500,
            "bearing_deg": 90,
            "receptions": 7,
            "snr_samples": 7,
            "avg_snr_db": -20,
        },
        {
            "center_distance_km": 0,
            "bearing_deg": None,
            "receptions": 2,
            "snr_samples": 0,
            "avg_snr_db": None,
        },
    ]

    distances = distance_distribution(records)
    bearings = bearing_distribution(records)

    assert distances[0]["receptions"] == 2
    assert distances[1]["receptions"] == 3
    assert distances[2]["receptions"] == 7

    assert bearings["sectors"][0]["receptions"] == 3
    assert bearings["sectors"][4]["receptions"] == 7
    assert bearings["undefined"]["receptions"] == 2

    assert distances[1]["avg_snr_db"] == -10
    assert distances[0]["avg_snr_db"] is None

    print("Distance distribution: OK")
    print("Bearing distribution: OK")
    print("Boundary handling: OK")
    print("Reception conservation: OK")


def aggregate(con, period, now=None):
    if period not in PERIODS:
        raise ValueError(f"Unknown period: {period}")

    now = now or datetime.now(timezone.utc)
    duration = PERIODS[period]

    until = now.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    since = (
        (now - duration).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        if duration is not None
        else None
    )

    # Use timestamp-first access for selective time windows.
    if period in ("1h", "24h", "7d"):
        source_sql = """
            FROM raw_telegrams AS r INDEXED BY idx_raw_timestamp
            CROSS JOIN decoded_telegrams AS d
                ON r.telegram_id = d.telegram_id
        """
    else:
        source_sql = """
            FROM decoded_telegrams AS d
            JOIN raw_telegrams AS r
                ON r.telegram_id = d.telegram_id
        """

    query = f"""
        SELECT
            r.receiver_id,
            r.antenna_id,
            r.mode,
            r.base_frequency_hz,
            a.latitude,
            a.longitude,
            d.locator,
            COUNT(*) AS receptions,
            COUNT(DISTINCT d.call2) AS stations,
            COUNT(r.snr_db) AS snr_samples,
            AVG(r.snr_db) AS avg_snr,
            MIN(r.snr_db) AS min_snr,
            MAX(r.snr_db) AS max_snr,
            MIN(r.timestamp_utc) AS first_seen,
            MAX(r.timestamp_utc) AS last_seen

        {source_sql}

        JOIN antennas AS a
            ON a.antenna_id = r.antenna_id

        WHERE (
              (
                  r.schema_version >= 2
                  AND d.decoder_version = ?
                  AND r.crc_valid = 1
              )
              OR
              (
                  r.schema_version = 1
                  AND d.decoder_version = 'legacy-v1'
              )
          )
          AND r.disposition = 'accepted'
          AND r.receiver_id IS NOT NULL
          AND d.locator IS NOT NULL
          AND d.locator_role = 'sender'
          AND a.latitude IS NOT NULL
          AND a.longitude IS NOT NULL
          AND r.timestamp_utc <= ?
    """

    params = [DECODER_VERSION, until]

    if since is not None:
        query += " AND r.timestamp_utc >= ?"
        params.append(since)

    query += """
        GROUP BY
            r.receiver_id,
            r.antenna_id,
            r.mode,
            r.base_frequency_hz,
            a.latitude,
            a.longitude,
            d.locator

        ORDER BY
            r.receiver_id,
            r.antenna_id,
            r.mode,
            r.base_frequency_hz,
            d.locator
    """

    groups = defaultdict(list)

    for row in con.execute(query, params):
        (
            receiver, antenna, mode, frequency,
            latitude, longitude, locator,
            receptions, stations, snr_samples,
            avg_snr, min_snr, max_snr,
            first_seen, last_seen
        ) = row

        record = dict(
            geometry(latitude, longitude, locator)
        )

        record.update(
            receptions=receptions,
            directly_identified_stations=stations,
            snr_samples=snr_samples,
            avg_snr_db=avg_snr,
            min_snr_db=min_snr,
            max_snr_db=max_snr,
            first_seen_utc=first_seen,
            last_seen_utc=last_seen,
        )

        key = (
            receiver, antenna, mode, frequency,
            latitude, longitude
        )

        groups[key].append(record)

    result_groups = []

    for key, records in groups.items():
        receiver, antenna, mode, frequency, lat, lon = key

        records.sort(
            key=lambda r: r["center_distance_km"],
            reverse=True
        )

        receptions = sum(r["receptions"] for r in records)

        average_distance = sum(
            r["center_distance_km"] * r["receptions"]
            for r in records
        ) / receptions

        snr_samples = sum(
            r["snr_samples"] for r in records
        )

        average_snr = (
            sum(
                r["avg_snr_db"] * r["snr_samples"]
                for r in records
                if r["snr_samples"]
            ) / snr_samples
            if snr_samples else None
        )

        result_groups.append({
            "receiver_id": receiver,
            "antenna_id": antenna,
            "mode": mode,
            "base_frequency_hz": frequency,
            "receiver_latitude": lat,
            "receiver_longitude": lon,
            "receptions": receptions,
            "locator_count": len(records),
            "locator4_count": sum(
                r["precision"] == 4 for r in records
            ),
            "locator6_count": sum(
                r["precision"] == 6 for r in records
            ),
            "avg_distance_km": average_distance,
            "max_distance_km": records[0]["center_distance_km"],
            "min_distance_km": records[-1]["center_distance_km"],
            "avg_snr_db": average_snr,
            "distance_distribution": distance_distribution(records),
            "bearing_distribution": bearing_distribution(records),
            "locators": records,
        })

    return {
        "aggregate_version": AGGREGATE_VERSION,
        "decoder_version": DECODER_VERSION,
        "geo_version": GEO_VERSION,
        "period": period,
        "since_utc": since,
        "until_utc": until,
        "groups": result_groups,
    }


def main():
    db = (
        ROOT / Path(
            CONFIG["raw_logging"]["database"]
        ).expanduser()
    ).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("V1 database protected.")

    now = datetime.now(timezone.utc)

    with sqlite3.connect(
        db.as_uri() + "?mode=ro",
        uri=True,
        timeout=30
    ) as con:

        con.execute("BEGIN")

        print(f"=== V2 AGGREGATION {AGGREGATE_VERSION} ===")

        for period in PERIODS:
            result = aggregate(con, period, now)

            print(f"\n=== PERIOD {period} ===")

            for group in result["groups"]:
                print(
                    group["receiver_id"],
                    group["antenna_id"],
                    group["mode"],
                    group["base_frequency_hz"]
                )

                print(f"Telegramme: {group['receptions']}")
                print(f"Locator:    {group['locator_count']}")
                print(f"Locator4:   {group['locator4_count']}")
                print(f"Locator6:   {group['locator6_count']}")

                print(
                    f"Avg km:     "
                    f"{group['avg_distance_km']:.1f}"
                )

                print(
                    f"Max km:     "
                    f"{group['max_distance_km']:.1f}"
                )

                print(
                    f"Min km:     "
                    f"{group['min_distance_km']:.1f}"
                )

                if period == "all":
                    print("\nEntfernungsverteilung:")

                    for entry in group["distance_distribution"]:
                        print(
                            f"  {entry['min_km']:5d} - "
                            f"{entry['max_km']:5d} km: "
                            f"{entry['receptions']:7d} "
                            f"({entry['percentage']:6.2f} %)"
                        )

                    print("\nEmpfangsrichtungen:")

                    for entry in group["bearing_distribution"]["sectors"]:
                        print(
                            f"  {entry['direction']:4s} "
                            f"{entry['center_deg']:6.1f} Grad: "
                            f"{entry['receptions']:7d} "
                            f"({entry['percentage']:6.2f} %)"
                        )

                print("Top 3 DX:")

                for record in group["locators"][:3]:
                    print(
                        f"  {record['locator']:8s} "
                        f"{record['center_distance_km']:9.1f} km "
                        f"[{record['min_distance_km']:.1f} - "
                        f"{record['max_distance_km']:.1f}] "
                        f"RX={record['receptions']}"
                    )

            encoded = json.dumps(
                result,
                separators=(",", ":"),
                allow_nan=False
            ).encode("utf-8")

            print(f"JSON size: {len(encoded):,} bytes")

        print("\nGeometry cache:", geometry.cache_info())
        print("Geographic aggregation: OK")


if __name__ == "__main__":
    selftest_distributions()
    main()
