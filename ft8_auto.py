#!/usr/bin/env python3
"""Run the FT8 importer only when SDRangel FT8 logging is active."""

import json
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

API = "http://127.0.0.1:8091/sdrangel"
IMPORTER = Path(__file__).with_name("ft8_import.py")


def api_get(endpoint):
    with urlopen(API + endpoint, timeout=3) as response:
        return json.load(response)


def main():
    try:
        status = api_get("")
        devices = status.get("devicesetlist", {}).get("deviceSets", [])

        for device_index, device in enumerate(devices):
            if device.get("samplingDevice", {}).get("state") != "running":
                continue

            for channel in device.get("channels", []):
                if channel.get("id") != "FT8Demod":
                    continue

                channel_index = channel["index"]
                endpoint = f"/deviceset/{device_index}/channel/{channel_index}/settings"
                settings = api_get(endpoint).get("FT8DemodSettings", {})

                if settings.get("logMessages") == 1:
                    print("FT8-Protokollierung aktiv. Import wird gestartet.")
                    subprocess.run([sys.executable, str(IMPORTER)], check=True)
                    return

        print("Keine aktive FT8-Protokollierung. Kein Import.")

    except (HTTPError, URLError, TimeoutError) as exc:
        print(f"SDRangel nicht erreichbar: {exc}. Kein Import.")


if __name__ == "__main__":
    main()
