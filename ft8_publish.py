#!/usr/bin/env python3
"""Publish FT8 statistics to Home Assistant via MQTT Discovery."""

import json
import subprocess
import sys
from ft8_mqtt import collect_stats

from ft8_config import (
    BROKER, PORT, TOPIC_BASE,
    HA_DEVICE_ID, HA_DEVICE_NAME, HA_ENTITY_PREFIX,
)
STATE_TOPIC = f"{TOPIC_BASE}/stats"

DEVICE = {
    "identifiers": [HA_DEVICE_ID],
    "name": HA_DEVICE_NAME,
    "manufacturer": "SDRangel",
    "model": "FT8 Demodulator",
}

SENSORS = {
    "total_rx": ("Telegramme gesamt", None, None, None),
    "today_rx": ("Telegramme heute", None, None, None),
    "rx_15m_current": ("Telegramme aktuelles 15-Minuten-Intervall", None, "measurement", None),
    "rx_15m_last": ("Telegramme letztes 15-Minuten-Intervall", None, "measurement", None),
    "today_avg_snr": ("SNR Durchschnitt heute", "dB", "measurement", None),
    "last_message": ("Letzte Nachricht", None, None, None),
    "last_rx_utc": ("Letzter Empfang", None, None, "timestamp"),
}


def publish(topic, payload):
    # Publish retained data with QoS 1 and check the broker response.
    subprocess.run(
        [
            "mosquitto_pub", "-h", BROKER, "-p", str(PORT),
            "-t", topic, "-m", json.dumps(payload, ensure_ascii=False),
            "-q", "1", "-r",
        ],
        check=True,
        timeout=10,
    )


def main():
    # Discovery is retained by MQTT; publish only when explicitly requested.
    if "--discovery" in sys.argv[1:]:
        # Register stable Home Assistant entities.
        for key, (name, unit, state_class, device_class) in SENSORS.items():
            config = {
                "name": name,
                "unique_id": HA_ENTITY_PREFIX + "_" + key,
                "state_topic": STATE_TOPIC,
                "value_template": "{{ value_json." + key + " }}",
                "device": DEVICE,
            }
            if key == "rx_15m_last":
                # Use the Home Assistant supervised interval topic.
                interval_topic = f"{TOPIC_BASE}/interval/15m_last"
                config["state_topic"] = interval_topic
                config["value_template"] = "{{ value_json.count }}"
                config["json_attributes_topic"] = interval_topic
                config["json_attributes_template"] = (
                    "{{ {'bucket_utc': value_json.bucket_utc, 'origin': value_json.origin} | to_json }}"
                )
            if unit:
                config["unit_of_measurement"] = unit
            if state_class:
                config["state_class"] = state_class
            if device_class:
                config["device_class"] = device_class

            topic = f"homeassistant/sensor/{HA_ENTITY_PREFIX}/{key}/config"
            publish(topic, config)

    # Publish one consistent statistics snapshot.
    stats = collect_stats()
    publish(STATE_TOPIC, stats)
    if "--discovery" in sys.argv[1:]:
        print(f"MQTT Discovery: {len(SENSORS)} Sensoren veröffentlicht")
    print("MQTT: FT8-Statistik aktualisiert")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
