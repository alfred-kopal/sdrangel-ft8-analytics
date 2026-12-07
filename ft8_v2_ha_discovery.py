#!/usr/bin/env python3
"""Home Assistant MQTT Discovery for FT8 Analytics V2."""

import argparse
import json

from ft8_config import CONFIG
from ft8_v2_publish import TOPIC_BASE, MAX_PAYLOAD, encode
from ft8_v2_mqtt import MQTTTransport
from ft8_v2_lock import publisher_lock

VERSION = "0.1.0"
CFG = CONFIG["mqtt_v2"]

PREFIX = CFG["homeassistant_discovery_prefix"]
DEVICE_ID = CFG["homeassistant_device_id"]

DEVICE = {
    "identifiers": [DEVICE_ID],
    "name": CFG["homeassistant_device_name"],
    "manufacturer": "SDRangel / FT8 Analytics",
    "model": "FT8 Analytics V2",
}

QUALITY_TOPIC = f"{TOPIC_BASE}/quality/state"

QUALITY_SENSORS = {
    "raw_events": ("Rohtelegrammereignisse", "raw.events", None),
    "accepted": ("Akzeptierte Telegramme", "raw.accepted", None),
    "duplicates": ("Duplikate", "raw.duplicates", None),
    "duplicate_pct": ("Duplikatquote", "raw.duplicate_pct", "%"),
    "crc_valid": ("CRC gültig", "raw.crc_valid", None),
    "crc_invalid": ("CRC ungültig", "raw.crc_invalid", None),
    "crc_unknown": ("CRC ungeprüft", "raw.crc_unknown", None),
    "crc_valid_pct": ("CRC Gültigkeitsquote", "raw.crc_valid_pct", "%"),
    "eligible": ("Dekodierbare Telegramme", "raw.eligible_for_decoding", None),
    "processed": ("Verarbeitete Telegramme", "decoder.processed", None),
    "pending": ("Ausstehende Dekodierungen", "decoder.pending", None),
    "processed_pct": ("Verarbeitungsquote", "decoder.processed_pct", "%"),
    "decoded": ("Decoderstatus Decoded", "decoder.statuses.decoded", None),
    "ambiguous": ("Mehrdeutige Telegramme", "decoder.statuses.ambiguous", None),
    "hash_candidate": ("Telegramme mit Hash-Kandidat", "decoder.statuses.hash_candidate", None),
    "hash_collision": ("Telegramme mit Hash-Kollision", "decoder.statuses.hash_collision", None),
    "unresolved_hash": ("Telegramme mit unbekanntem Hash", "decoder.statuses.unresolved_hash", None),
    "with_locator": ("Telegramme mit Locator", "decoder.with_locator", None),
    "with_sender_locator": ("Telegramme mit Sender-Locator", "decoder.with_sender_locator", None),
    "locator_pct": ("Locator-Quote", "decoder.locator_pct", "%"),
    "known_callsigns": ("Bekannte Rufzeichen", "callsigns.known", None),
    "callsign_observations": ("Rufzeichenbeobachtungen", "callsigns.observations", None),
    "hash_references": ("Hash-Referenzen", "hash_total.references", None),
    "hash_unique": ("Hash-Einzelkandidaten", "hash_total.unique_candidates", None),
    "hash_unresolved": ("Hash-Referenzen ohne Kandidat", "hash_total.unresolved", None),
    "hash_collisions": ("Hash-Referenzen mit Kollision", "hash_total.collisions", None),
    "hash_unique_pct": ("Hash-Einzelkandidatenquote", "hash_total.unique_candidate_pct", "%"),
}

for width in (10, 12, 22):
    for key, name, unit in (
        ("distinct_hashes", "Unterschiedliche Hash-Werte", None),
        ("collision_groups", "Kollisionsgruppen", None),
        ("max_candidates", "Maximale Kandidatenanzahl", None),
        ("occupancy_pct", "Hash-Raum-Belegung", "%"),
        ("references", "Hash-Referenzen", None),
        ("unique_candidates", "Einzelkandidaten", None),
        ("unresolved", "Unbekannte Hashes", None),
        ("collisions", "Mehrdeutige Hashes", None),
        ("unique_candidate_pct", "Einzelkandidatenquote", "%"),
    ):
        QUALITY_SENSORS[f"hash{width}_{key}"] = (
            f"{width}-Bit {name}",
            f"hash.{width}.{key}",
            unit,
        )


def value_template(path):
    parts = path.split(".")

    expression = "value_json" + "".join(
        "[" + json.dumps(part) + "]"
        for part in parts
    )

    if path.startswith("decoder.statuses."):
        key = parts[-1]
        return (
            "{{ value_json.decoder.statuses.get("
            + json.dumps(key)
            + ", 0) }}"
        )

    return "{{ " + expression + " }}"


def prepare_discovery():
    result = {}

    expiry = max(
        180,
        int(3 * CFG["distribution_interval_seconds"])
    )

    for key, (name, field, unit) in QUALITY_SENSORS.items():
        object_id = f"{DEVICE_ID}_quality_{key}"

        config = {
            "name": name,
            "unique_id": object_id,
            "default_entity_id": f"sensor.{object_id}",
            "state_topic": QUALITY_TOPIC,
            "value_template": value_template(field),
            "device": DEVICE,
            "state_class": "measurement",
            "expire_after": expiry,
        }

        if unit:
            config["unit_of_measurement"] = unit

        topic = (
            f"{PREFIX}/sensor/"
            f"{DEVICE_ID}/quality_{key}/config"
        )

        result[topic] = config

    object_id = f"{DEVICE_ID}_quality_updated"

    result[
        f"{PREFIX}/sensor/{DEVICE_ID}/quality_updated/config"
    ] = {
        "name": "Qualitätsstatistik aktualisiert",
        "unique_id": object_id,
        "default_entity_id": f"sensor.{object_id}",
        "state_topic": QUALITY_TOPIC,
        "value_template": "{{ value_json.timestamp_utc }}",
        "device_class": "timestamp",
        "expire_after": expiry,
        "device": DEVICE,
    }

    ids = set()

    for topic, config in result.items():
        assert config["unique_id"] not in ids
        ids.add(config["unique_id"])

        assert len(encode(config)) <= MAX_PAYLOAD
        assert config["state_topic"] == QUALITY_TOPIC

    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()

    if TOPIC_BASE != "sdrangel/ft8/v2":
        raise SystemExit("Unexpected MQTT namespace.")

    configs = prepare_discovery()

    print(f"Discovery version: {VERSION}")
    print(f"Device: {DEVICE_ID}")
    print(f"State topic: {QUALITY_TOPIC}")
    print(f"Entities: {len(configs)}")
    print(f"Maximum payload: {max(len(encode(c)) for c in configs.values())} bytes")

    if args.publish:
        if not CFG["enabled"] or not CFG["homeassistant_discovery"]:
            raise SystemExit("Home Assistant Discovery disabled.")

        with publisher_lock():
            with MQTTTransport() as transport:
                for topic, config in configs.items():
                    transport.publish(
                        topic, encode(config), retain=True
                    )

        print("Home Assistant Discovery published.")

    else:
        for config in configs.values():
            print(
                config["unique_id"],
                "=>",
                config["value_template"],
            )

        print("Dry run complete. MQTT unchanged.")

    print("Discovery configuration validation: OK")


if __name__ == "__main__":
    main()
