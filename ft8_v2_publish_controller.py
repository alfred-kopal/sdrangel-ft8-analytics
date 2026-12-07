#!/usr/bin/env python3
"""Publication controller for FT8 Analytics V2."""

import argparse
import time

from ft8_config import CONFIG
from ft8_v2_publish import (
    TOPIC_BASE,
    prepare,
)
from ft8_v2_mqtt import MQTTTransport
from ft8_v2_buffer import publish_dataset
from ft8_v2_lock import (
    publisher_lock,
    PublisherBusy,
)

from ft8_v2_quality_publish import (
    prepare_quality,
    STATE_TOPIC as QUALITY_STATE_TOPIC,
)

CONTROLLER_VERSION = "0.4.0"
CFG = CONFIG["mqtt_v2"]

KINDS = ("summary", "distribution", "map")


def run(kinds, publish=False):
    started = time.monotonic()

    if publish and not CFG["enabled"]:
        raise SystemExit(
            "MQTT V2 publishing disabled in configuration."
        )

    if TOPIC_BASE != "sdrangel/ft8/v2":
        raise SystemExit(
            "Unexpected MQTT namespace. Publication blocked."
        )

    if publish and (
        CFG["qos"] != 1 or not CFG["retain"]
    ):
        raise SystemExit(
            "Double buffering requires QoS 1 and retain."
        )

    with publisher_lock():
        prepared = prepare(kinds=kinds)

        jobs = [
            (period, kind, datasets[kind])
            for period, datasets in prepared.items()
            for kind in kinds
        ]

        total_chunks = sum(
            len(dataset["chunks"])
            for _, _, dataset in jobs
        )

        total_bytes = sum(
            len(chunk)
            for _, _, dataset in jobs
            for chunk in dataset["chunks"]
        )

        print(f"Controller: {CONTROLLER_VERSION}")
        print(f"Mode: {'PUBLISH' if publish else 'DRY RUN'}")
        print(f"Topic base: {TOPIC_BASE}")
        print(f"Selected kinds: {', '.join(kinds)}")
        print(f"Datasets: {len(jobs)}")
        print(f"Chunks: {total_chunks}")
        print(f"Payload bytes: {total_bytes}")

        quality_payload = (
            prepare_quality()
            if "distribution" in kinds
            else None
        )

        if quality_payload is not None:
            print(
                f"Quality payload: "
                f"{len(quality_payload)} bytes"
            )

        if publish:
            with MQTTTransport() as transport:
                bases = [
                    f"{TOPIC_BASE}/{kind}/{period}"
                    for period, kind, _ in jobs
                ]

                preload_started = time.monotonic()

                cached = transport.preload_manifests(bases)

                preload_elapsed = (
                    time.monotonic() - preload_started
                )

                print(
                    f"Cached manifests: {cached} "
                    f"({preload_elapsed * 1000:.1f} ms)",
                    flush=True,
                )

                for period, kind, dataset in jobs:
                    base = f"{TOPIC_BASE}/{kind}/{period}"

                    manifest = publish_dataset(
                        transport,
                        base,
                        dataset,
                        reader=transport.read_manifest,
                    )

                    print(
                        f"{kind:14s} {period:4s} "
                        f"slot={manifest['slot']} "
                        f"chunks={manifest['chunks']} OK",
                        flush=True,
                    )

                if quality_payload is not None:
                    transport.publish(
                        QUALITY_STATE_TOPIC,
                        quality_payload,
                        retain=True,
                    )

                    print(
                        "Quality statistics: OK "
                        f"({len(quality_payload)} bytes)"
                    )

                print(
                    f"Manifest cache hits: "
                    f"{transport.manifest_cache_hits}"
                )

                print(
                    f"Manifest cache misses: "
                    f"{transport.manifest_cache_misses}"
                )

            print("MQTT publication completed.")

        else:
            for period, kind, dataset in jobs:
                manifest = dataset["manifest"]

                print(
                    f"{kind:14s} {period:4s} "
                    f"chunks={manifest['chunks']:3d} "
                    f"SHA256={manifest['sha256'][:16]}..."
                )

            print("Dry run complete. MQTT unchanged.")

        print(
            f"Elapsed: {time.monotonic() - started:.3f} s"
        )


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--publish",
        action="store_true",
        help="Enable actual MQTT publication",
    )

    parser.add_argument(
        "--kind",
        choices=(*KINDS, "all"),
        default="all",
    )

    args = parser.parse_args()

    kinds = (
        KINDS if args.kind == "all"
        else (args.kind,)
    )

    try:
        run(kinds, args.publish)
    except PublisherBusy as exc:
        print(f"SKIPPED: {exc}")
        raise SystemExit(75)


if __name__ == "__main__":
    main()
