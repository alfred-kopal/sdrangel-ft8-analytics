#!/usr/bin/env python3
"""Double-buffered MQTT snapshot publication for FT8 V2."""

import hashlib
import json
import subprocess

from ft8_config import CONFIG, BROKER, PORT
from ft8_v2_publish import (
    TOPIC_BASE,
    MAX_PAYLOAD,
    encode,
    make_dataset,
    verify_dataset,
)

CFG = CONFIG["mqtt_v2"]


def read_manifest(base):
    topic = f"{base}/manifest"

    result = subprocess.run(
        [
            "mosquitto_sub",
            "-h", BROKER,
            "-p", str(PORT),
            "-t", topic,
            "-q", "1",
            "-C", "1",
            "-W", "2",
        ],
        capture_output=True,
        timeout=6,
    )

    if result.returncode == 27 and not result.stdout:
        return None

    result.check_returncode()

    manifest = json.loads(result.stdout)

    if manifest.get("slot") not in ("a", "b"):
        raise ValueError(f"Invalid manifest slot: {base}")

    return manifest


def publish_dataset(transport, base, dataset, reader=read_manifest):
    verify_dataset(dataset)

    previous = reader(base)

    active = previous["slot"] if previous else None
    inactive = "b" if active == "a" else "a"

    slot_manifest = reader(f"{base}/{inactive}")

    old_count = (
        slot_manifest["chunks"]
        if slot_manifest else 0
    )

    if not isinstance(old_count, int) or old_count < 0:
        raise ValueError("Invalid previous chunk count")

    pending = reader(f"{base}/{inactive}/pending")

    if pending:
        pending_count = pending["chunks"]

        if type(pending_count) is not int or pending_count < 0:
            raise ValueError("Invalid pending chunk count")

        old_count = max(old_count, pending_count)

    chunks = dataset["chunks"]

    manifest = dict(
        dataset["manifest"],
        slot=inactive
    )

    encoded_manifest = encode(manifest)

    if len(encoded_manifest) > MAX_PAYLOAD:
        raise ValueError("Manifest exceeds payload limit")

    # Record the high-water mark before writing chunks.
    transport.publish(
        f"{base}/{inactive}/pending/manifest",
        encode({
            "slot": inactive,
            "snapshot": manifest["snapshot"],
            "chunks": max(old_count, len(chunks)),
        }),
        retain=True
    )

    # Populate the inactive buffer.
    for index, payload in enumerate(chunks):
        transport.publish(
            f"{base}/{inactive}/{index}",
            payload,
            retain=True
        )

    # Remove obsolete chunks from the inactive buffer.
    for index in range(len(chunks), old_count):
        transport.publish(
            f"{base}/{inactive}/{index}",
            b"",
            retain=True
        )

    # Store slot metadata for future cleanup.
    transport.publish(
        f"{base}/{inactive}/manifest",
        encoded_manifest,
        retain=True
    )

    # Mark the slot as complete without deleting its marker.
    transport.publish(
        f"{base}/{inactive}/pending/manifest",
        encode({
            "slot": inactive,
            "snapshot": manifest["snapshot"],
            "chunks": 0,
        }),
        retain=True
    )

    # Commit the new authoritative snapshot.
    transport.publish(
        f"{base}/manifest",
        encoded_manifest,
        retain=True
    )

    return manifest


class MemoryTransport:
    """Offline retained MQTT simulation."""

    def __init__(self):
        self.messages = {}
        self.history = []
        self.fail_at = None

    def publish(self, topic, payload, retain=True):
        if self.fail_at == len(self.history):
            raise RuntimeError("Simulated MQTT failure")

        assert retain

        self.history.append(topic)

        if payload:
            self.messages[topic] = payload
        else:
            self.messages.pop(topic, None)

    def read(self, base):
        payload = self.messages.get(f"{base}/manifest")
        return json.loads(payload) if payload else None

    def reconstruct(self, base):
        manifest = self.read(base)

        chunks = [
            self.messages[
                f"{base}/{manifest['slot']}/{index}"
            ]
            for index in range(manifest["chunks"])
        ]

        return verify_dataset({
            "manifest": manifest,
            "chunks": chunks,
        })


def selftest():
    transport = MemoryTransport()
    base = TOPIC_BASE + "/diagnostics/offline"

    first = {"values": list(range(10000))}
    second = {"values": list(range(5000))}
    third = {"values": [1, 2, 3]}

    for index, data in enumerate((first, second, third)):
        dataset = make_dataset(
            data, f"test-{index}", "all", "map"
        )

        manifest = publish_dataset(
            transport, base, dataset,
            reader=transport.read
        )

        expected = "a" if index % 2 == 0 else "b"

        assert manifest["slot"] == expected
        assert transport.reconstruct(base) == data
        assert transport.history[-1] == f"{base}/manifest"

        print(
            f"Snapshot {index}: "
            f"slot={expected}, "
            f"chunks={manifest['chunks']} OK"
        )

    retained = [
        topic for topic in transport.messages
        if topic.startswith(f"{base}/a/")
        and topic.rsplit("/", 1)[-1].isdigit()
    ]

    assert len(retained) == 1
    print("Obsolete chunk cleanup: OK")

    previous = transport.read(base)

    dataset = make_dataset(
        first, "failed-snapshot", "all", "map"
    )

    transport.fail_at = len(transport.history) + 1

    try:
        publish_dataset(
            transport, base, dataset,
            reader=transport.read
        )
    except RuntimeError as exc:
        assert str(exc) == "Simulated MQTT failure"
    else:
        raise AssertionError("Expected simulated failure")

    assert transport.read(base) == previous
    assert transport.reconstruct(base) == third

    print("Interrupted publication: OK")
    print("Previous snapshot preserved: OK")

    transport.fail_at = None

    manifest = publish_dataset(
        transport, base, dataset,
        reader=transport.read
    )

    assert manifest["slot"] == "b"
    assert transport.reconstruct(base) == first

    print("Recovery after failure: OK")
    print("All double-buffering self-tests passed.")



def selftest_orphan_cleanup():
    transport = MemoryTransport()
    base = TOPIC_BASE + "/diagnostics/orphan-test"

    small = make_dataset(
        {"values": [1]}, "small", "all", "map"
    )

    large = make_dataset(
        {"values": list(range(20000))},
        "large", "all", "map"
    )

    publish_dataset(
        transport, base, small,
        reader=transport.read
    )

    previous = transport.read(base)

    transport.fail_at = len(transport.history) + 5

    try:
        publish_dataset(
            transport, base, large,
            reader=transport.read
        )
    except RuntimeError as exc:
        assert str(exc) == "Simulated MQTT failure"
    else:
        raise AssertionError("Expected simulated interruption")

    assert transport.read(base) == previous
    assert transport.read(f"{base}/b/pending") is not None
    assert f"{base}/b/2" in transport.messages

    print("Interrupted first slot publication: OK")
    print("Pending manifest preserved: OK")

    transport.fail_at = None

    manifest = publish_dataset(
        transport, base, small,
        reader=transport.read
    )

    assert manifest["slot"] == "b"
    assert transport.reconstruct(base) == {"values": [1]}
    pending = transport.read(f"{base}/b/pending")
    assert pending is not None
    assert pending["chunks"] == 0
    assert pending["slot"] == "b"
    assert pending["snapshot"] == manifest["snapshot"]

    retained = [
        topic for topic in transport.messages
        if topic.startswith(f"{base}/b/")
        and topic.rsplit("/", 1)[-1].isdigit()
    ]

    assert len(retained) == 1

    print("Orphaned chunk cleanup: OK")
    print("Persistent completed marker: OK")
    print("All interruption recovery tests passed.")


if __name__ == "__main__":
    selftest()
    selftest_orphan_cleanup()
