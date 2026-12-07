#!/usr/bin/env python3
"""Consistent MQTT snapshots for FT8 Analytics V2."""

import hashlib
import json
import sqlite3
import uuid

from datetime import datetime, timezone
from pathlib import Path

from ft8_config import CONFIG, ROOT
from ft8_v2_aggregate import aggregate, PERIODS

PUBLISH_VERSION = "0.2.0"

MQTT_CONFIG = CONFIG["mqtt_v2"]
TOPIC_BASE = MQTT_CONFIG["topic_base"].rstrip("/")
MAX_PAYLOAD = int(MQTT_CONFIG["max_payload_bytes"])


def encode(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False
    ).encode("utf-8")


def make_chunks(data, snapshot, period, kind):
    """Split JSON into bounded, independently encoded chunks."""

    if MAX_PAYLOAD < 512:
        raise ValueError("MQTT payload limit too small")

    chunks = []
    remaining = encode(data).decode("utf-8")

    def package(text, index):
        return encode({
            "snapshot": snapshot,
            "period": period,
            "kind": kind,
            "index": index,
            "data": text,
        })

    while remaining:
        low = 1
        high = min(len(remaining), MAX_PAYLOAD)
        best = 0

        while low <= high:
            middle = (low + high) // 2

            candidate = package(
                remaining[:middle], len(chunks)
            )

            if len(candidate) <= MAX_PAYLOAD:
                best = middle
                low = middle + 1
            else:
                high = middle - 1

        if not best:
            raise RuntimeError("Unable to create MQTT chunk")

        chunks.append(
            package(remaining[:best], len(chunks))
        )

        remaining = remaining[best:]

    return chunks


def make_dataset(data, snapshot, period, kind):
    chunks = make_chunks(
        data, snapshot, period, kind
    )

    manifest = {
        "publisher_version": PUBLISH_VERSION,
        "snapshot": snapshot,
        "period": period,
        "kind": kind,
        "chunks": len(chunks),
        "bytes": len(encode(data)),
        "sha256": hashlib.sha256(
            b"".join(chunks)
        ).hexdigest(),
        "data_sha256": hashlib.sha256(
            encode(data)
        ).hexdigest(),
    }

    return {
        "manifest": manifest,
        "chunks": chunks,
    }


def verify_dataset(dataset):
    manifest = dataset["manifest"]
    chunks = dataset["chunks"]

    assert len(chunks) == manifest["chunks"]

    assert hashlib.sha256(
        b"".join(chunks)
    ).hexdigest() == manifest["sha256"]

    parts = []

    for index, chunk in enumerate(chunks):
        assert len(chunk) <= MAX_PAYLOAD

        item = json.loads(chunk)

        assert item["index"] == index
        assert item["snapshot"] == manifest["snapshot"]
        assert item["period"] == manifest["period"]
        assert item["kind"] == manifest["kind"]

        parts.append(item["data"])

    reconstructed = "".join(parts).encode("utf-8")

    assert len(reconstructed) == manifest["bytes"]

    assert hashlib.sha256(
        reconstructed
    ).hexdigest() == manifest["data_sha256"]

    return json.loads(reconstructed)


def split_period(result):
    metadata = {
        key: value
        for key, value in result.items()
        if key != "groups"
    }

    summary = dict(metadata, groups=[])
    distribution = dict(metadata, groups=[])
    map_data = dict(metadata, groups=[])

    identity = (
        "receiver_id",
        "antenna_id",
        "mode",
        "base_frequency_hz",
    )

    for group in result["groups"]:
        common = {
            key: group[key]
            for key in identity
        }

        summary["groups"].append({
            key: value
            for key, value in group.items()
            if key not in (
                "locators",
                "distance_distribution",
                "bearing_distribution",
                "receiver_latitude",
                "receiver_longitude",
            )
        })

        distribution["groups"].append(dict(
            common,
            distance_distribution=group[
                "distance_distribution"
            ],
            bearing_distribution=group[
                "bearing_distribution"
            ],
        ))

        map_data["groups"].append(dict(
            common,
            receiver_latitude=group[
                "receiver_latitude"
            ],
            receiver_longitude=group[
                "receiver_longitude"
            ],
            locators=group["locators"],
        ))

    return {
        "summary": summary,
        "distribution": distribution,
        "map": map_data,
    }


def prepare(kinds=("summary", "distribution", "map")):
    db = (
        ROOT / Path(
            CONFIG["raw_logging"]["database"]
        ).expanduser()
    ).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("V1 database protected.")

    now = datetime.now(timezone.utc)
    snapshot = uuid.uuid4().hex
    result = {}

    with sqlite3.connect(
        db.as_uri() + "?mode=ro",
        uri=True,
        timeout=30
    ) as con:

        con.execute("BEGIN")

        for period in PERIODS:
            aggregated = aggregate(con, period, now)
            datasets = split_period(aggregated)

            result[period] = {}

            for kind, data in datasets.items():
                if kind not in kinds:
                    continue

                dataset = make_dataset(
                    data, snapshot, period, kind
                )

                reconstructed = verify_dataset(dataset)

                if reconstructed != data:
                    raise RuntimeError(
                        f"Roundtrip mismatch: {period}/{kind}"
                    )

                result[period][kind] = dataset

    return result


def selftest():
    original = {
        "text": 'Unicode: äöü € / "quoted" ' * 500,
        "values": list(range(1000)),
        "empty": [],
    }

    dataset = make_dataset(
        original, "test-snapshot", "all", "test"
    )

    assert verify_dataset(dataset) == original

    empty = make_dataset(
        {}, "empty-snapshot", "all", "test"
    )

    assert verify_dataset(empty) == {}

    print("Chunk size validation: OK")
    print("UTF-8 roundtrip: OK")
    print("SHA256 validation: OK")
    print("Empty dataset handling: OK")


def main():
    selftest()

    data = prepare()

    print(f"\n=== V2 MQTT PUBLISHER {PUBLISH_VERSION} ===")
    print(f"Topic base: {TOPIC_BASE}")
    print(f"Maximum payload: {MAX_PAYLOAD} bytes")

    total_chunks = 0
    total_bytes = 0

    for period, datasets in data.items():
        print(f"\n=== PERIOD {period} ===")

        for kind, dataset in datasets.items():
            chunks = dataset["chunks"]
            manifest = dataset["manifest"]

            largest = max(map(len, chunks))
            size = sum(map(len, chunks))

            total_chunks += len(chunks)
            total_bytes += size

            print(
                f"{kind:14s} "
                f"Chunks={len(chunks):3d} "
                f"Max={largest:4d} B "
                f"Total={size:8d} B "
                f"SHA256={manifest['sha256'][:16]}..."
            )

    print("\n=== TOTAL ===")
    print(f"Chunks: {total_chunks}")
    print(f"Payload bytes: {total_bytes}")
    print("All dataset roundtrips: OK")
    print("Dry run complete. MQTT unchanged.")


if __name__ == "__main__":
    main()
