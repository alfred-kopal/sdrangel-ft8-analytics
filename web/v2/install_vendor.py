#!/usr/bin/env python3
"""Reproducible browser library installation for FT8 Analytics V2."""

import argparse
import base64
import hashlib
import io
import json
import tarfile
import urllib.request

from pathlib import Path


VERSION = "0.1.0"
ROOT = Path(__file__).resolve().parent

FILE_MAP = {
    "mqtt": {
        "package/dist/mqtt.min.js": "lib/mqtt.min.js",
        "package/LICENSE.md": "lib/licenses/mqtt/LICENSE.md",
    },
    "echarts": {
        "package/dist/echarts.min.js": "lib/echarts.min.js",
        "package/LICENSE": "lib/licenses/echarts/LICENSE",
        "package/NOTICE": "lib/licenses/echarts/NOTICE",
        "package/licenses/LICENSE-d3":
            "lib/licenses/echarts/LICENSE-d3",
    },
    "leaflet": {
        "package/dist/leaflet.js": "lib/leaflet/leaflet.js",
        "package/dist/leaflet.css": "lib/leaflet/leaflet.css",
        "package/LICENSE": "lib/licenses/leaflet/LICENSE",
        **{
            f"package/dist/images/{name}":
                f"lib/leaflet/images/{name}"
            for name in (
                "layers.png",
                "layers-2x.png",
                "marker-icon.png",
                "marker-icon-2x.png",
                "marker-shadow.png",
            )
        },
    },
}


def verify_file(data, expected, name):
    if len(data) != expected["bytes"]:
        raise ValueError(f"Size mismatch: {name}")

    if hashlib.sha256(data).hexdigest() != expected["sha256"]:
        raise ValueError(f"SHA256 mismatch: {name}")


def load_archive(package, cache):
    name = package["archive"]
    path = cache / name

    if path.is_file():
        data = path.read_bytes()
        origin = "cache"
    else:
        print(f"Downloading: {name}")

        with urllib.request.urlopen(
            package["url"], timeout=60
        ) as response:
            data = response.read(package["archive_bytes"] + 1)

        origin = "download"

    if len(data) != package["archive_bytes"]:
        raise ValueError(f"Archive size mismatch: {name}")

    digest = base64.b64encode(
        hashlib.sha512(data).digest()
    ).decode("ascii")

    if "sha512-" + digest != package["integrity"]:
        raise ValueError(f"Archive SHA512 mismatch: {name}")

    print(f"PASS  {name} ({origin})")

    if origin == "download":
        cache.mkdir(parents=True, exist_ok=True)

        with path.open("xb") as f:
            f.write(data)

    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path.home() / ".cache/ft8-v2/vendor"
    )

    parser.add_argument(
        "--verify-only",
        action="store_true"
    )

    args = parser.parse_args()

    lock = json.loads(
        (ROOT / "vendor.lock.json").read_text()
    )

    if lock["schema_version"] != 1:
        raise ValueError("Unsupported vendor lock schema")

    expected = lock["files"]

    print(f"FT8 V2 Vendor Installer {VERSION}")

    if args.verify_only:
        for name, metadata in expected.items():
            verify_file(
                (ROOT / name).read_bytes(),
                metadata,
                name
            )
            print(f"PASS  {name}")

        print(f"\nVendor verification: {len(expected)} PASS")
        return

    prepared = {}

    for package in lock["packages"]:
        archive = load_archive(package, args.cache_dir)

        with tarfile.open(
            fileobj=io.BytesIO(archive),
            mode="r:gz"
        ) as tar:

            for member, destination in FILE_MAP[
                package["name"]
            ].items():

                entry = tar.getmember(member)

                if not entry.isfile():
                    raise ValueError(f"Invalid archive member: {member}")

                data = tar.extractfile(entry).read()

                verify_file(
                    data,
                    expected[destination],
                    destination
                )

                prepared[destination] = data

    if set(prepared) != set(expected):
        raise ValueError("Incomplete file inventory")

    for name, data in prepared.items():
        path = ROOT / name

        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"Existing file differs: {name}")

    installed = 0
    unchanged = 0

    for name, data in prepared.items():
        path = ROOT / name

        if path.exists():
            unchanged += 1
            print(f"UNCHANGED  {name}")
            continue

        path.parent.mkdir(parents=True, exist_ok=True)

        with path.open("xb") as f:
            f.write(data)

        installed += 1
        print(f"INSTALLED  {name}")

    print("\n=== VENDOR INSTALLATION ===")
    print("Verified:", len(prepared))
    print("Installed:", installed)
    print("Unchanged:", unchanged)
    print("Vendor installation: PASS")


if __name__ == "__main__":
    main()
