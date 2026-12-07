#!/usr/bin/env python3
"""Run the FT8 importer only when SDRangel FT8 logging is active."""

import json
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from ft8_config import API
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

                    # Incrementally aggregate new FT8 receptions before publishing.
                    aggregator = Path(__file__).with_name("ft8_aggregate.py")
                    subprocess.run([sys.executable, str(aggregator)], check=True)

                    # Update the incremental DXCC/callsign statistics.
                    country_aggregator = Path(__file__).with_name(
                        "ft8_country_aggregate.py"
                    )
                    subprocess.run(
                        [sys.executable, str(country_aggregator)],
                        check=True,
                    )

                    # Update daily DXCC/callsign statistics incrementally.
                    period_aggregator = Path(__file__).with_name(
                        "ft8_country_periods.py"
                    )
                    subprocess.run(
                        [sys.executable, str(period_aggregator)],
                        check=True,
                    )

                    # Publish updated reception statistics to Home Assistant.
                    publisher = Path(__file__).with_name("ft8_publish.py")
                    subprocess.run([sys.executable, str(publisher)], check=True)
                    return

        print("Keine aktive FT8-Protokollierung. Kein Import.")

    except (HTTPError, URLError, TimeoutError) as exc:
        print(f"SDRangel nicht erreichbar: {exc}. Kein Import.")


if __name__ == "__main__":
    main()
