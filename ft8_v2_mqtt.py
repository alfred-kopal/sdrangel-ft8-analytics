#!/usr/bin/env python3
"""Confirmed MQTT transport for FT8 Analytics V2."""

import threading
import json
import uuid

import paho.mqtt.client as mqtt

from ft8_config import CONFIG, BROKER, PORT

CFG = CONFIG["mqtt_v2"]
TRANSPORT_VERSION = "0.2.0"


class MQTTTransport:

    def __init__(self):
        self.connected = threading.Event()
        self.connect_error = None
        self.cache_lock = threading.Lock()
        self.manifest_cache = {}
        self.subscription_ready = threading.Event()
        self.barrier_ready = threading.Event()
        self.subscription_error = None
        self.barrier_topic = None
        self.barrier_token = None
        self.publish_results = {}
        self.manifest_cache_hits = 0
        self.manifest_cache_misses = 0

        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=CFG["client_id"],
            protocol=mqtt.MQTTv5,
            reconnect_on_failure=False,
        )

        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_subscribe = self.on_subscribe
        self.client.on_message = self.on_message
        self.client.on_publish = self.on_publish

    def on_connect(
        self, client, userdata, flags,
        reason_code, properties
    ):
        if reason_code.is_failure:
            self.connect_error = str(reason_code)

        self.connected.set()

    def on_disconnect(
        self, client, userdata, flags,
        reason_code, properties
    ):
        self.connected.clear()

    def on_subscribe(
        self, client, userdata, mid,
        reason_codes, properties
    ):
        if any(code.is_failure for code in reason_codes):
            self.subscription_error = str(reason_codes)

        self.subscription_ready.set()

    def on_publish(
        self, client, userdata, mid,
        reason_code, properties
    ):
        with self.cache_lock:
            self.publish_results[mid] = (
                reason_code.is_failure,
                str(reason_code),
            )

    def on_message(self, client, userdata, message):
        if message.topic == self.barrier_topic:
            if message.payload == self.barrier_token:
                self.barrier_ready.set()
            return

        if message.topic.endswith("/manifest"):
            with self.cache_lock:
                if message.payload:
                    self.manifest_cache[message.topic] = (
                        bytes(message.payload)
                    )
                else:
                    self.manifest_cache.pop(
                        message.topic, None
                    )

    def preload_manifests(self, bases):
        if not self.client.is_connected():
            raise RuntimeError("MQTT disconnected")

        subscriptions = set()

        for base in bases:
            subscriptions.add(f"{base}/manifest")

            for slot in ("a", "b"):
                subscriptions.add(
                    f"{base}/{slot}/manifest"
                )
                subscriptions.add(
                    f"{base}/{slot}/pending/manifest"
                )

        token = uuid.uuid4().hex

        self.barrier_topic = (
            CFG["topic_base"].rstrip("/")
            + "/diagnostics/barrier/"
            + token
        )

        self.barrier_token = token.encode("ascii")

        subscriptions.add(self.barrier_topic)

        self.subscription_ready.clear()
        self.barrier_ready.clear()
        self.subscription_error = None

        with self.cache_lock:
            self.manifest_cache.clear()

        result, mid = self.client.subscribe([
            (topic, 1)
            for topic in sorted(subscriptions)
        ])

        if result != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(
                f"Subscription failed: {result}"
            )

        if not self.subscription_ready.wait(
            CFG["connect_timeout_seconds"]
        ):
            raise TimeoutError("Manifest SUBACK timeout")

        if self.subscription_error:
            raise RuntimeError(self.subscription_error)

        self.publish(
            self.barrier_topic,
            self.barrier_token,
            retain=False,
        )

        if not self.barrier_ready.wait(
            CFG["connect_timeout_seconds"]
        ):
            raise TimeoutError("Manifest barrier timeout")

        if not self.client.is_connected():
            raise RuntimeError("MQTT disconnected")

        with self.cache_lock:
            return len(self.manifest_cache)

    def read_manifest(self, base):
        from ft8_v2_buffer import read_manifest

        topic = f"{base}/manifest"

        if not self.client.is_connected():
            raise RuntimeError("MQTT disconnected")

        with self.cache_lock:
            payload = self.manifest_cache.get(topic)

        if payload is None:
            self.manifest_cache_misses += 1
            return read_manifest(base)

        self.manifest_cache_hits += 1
        manifest = json.loads(payload)

        if manifest.get("slot") not in ("a", "b"):
            raise ValueError(f"Invalid manifest: {topic}")

        return manifest

    def __enter__(self):
        self.client.connect(
            BROKER,
            PORT,
            keepalive=int(CFG["keepalive_seconds"])
        )

        self.client.loop_start()

        try:
            if not self.connected.wait(
                timeout=CFG["connect_timeout_seconds"]
            ):
                raise TimeoutError("MQTT CONNACK timeout")

            if self.connect_error:
                raise RuntimeError(self.connect_error)

            if not self.client.is_connected():
                raise RuntimeError("MQTT connection unavailable")

        except Exception:
            self.close()
            raise

        return self

    def close(self):
        try:
            self.client.disconnect()
        finally:
            self.client.loop_stop()

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def publish(self, topic, payload, retain=True):
        if not self.client.is_connected():
            raise RuntimeError("MQTT client disconnected")

        if len(payload) > CFG["max_payload_bytes"]:
            raise ValueError("MQTT payload exceeds limit")

        info = self.client.publish(
            topic,
            payload,
            qos=1,
            retain=retain,
        )

        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            raise RuntimeError(
                f"MQTT publish failed: {info.rc}"
            )

        info.wait_for_publish(
            timeout=CFG["publish_timeout_seconds"]
        )

        if not info.is_published():
            raise TimeoutError(
                f"MQTT PUBACK timeout: {topic}"
            )

        with self.cache_lock:
            result = self.publish_results.pop(
                info.mid, None
            )

        if result is None:
            raise RuntimeError(
                f"Missing PUBACK result: {topic}"
            )

        failed, reason = result

        if failed:
            raise RuntimeError(
                f"PUBACK rejected: {topic}: {reason}"
            )

        if retain and topic.endswith("/manifest"):
            with self.cache_lock:
                if payload:
                    self.manifest_cache[topic] = bytes(
                        payload
                    )
                else:
                    self.manifest_cache.pop(topic, None)

        return info.mid


def selftest():
    test_topic = (
        CFG["topic_base"].rstrip("/")
        + "/diagnostics/test/"
        + uuid.uuid4().hex
    )

    payload = b"FT8 V2 MQTT transport test"

    print(f"Broker: {BROKER}:{PORT}")

    with MQTTTransport() as transport:
        print("MQTT connection: OK")

        mid = transport.publish(
            test_topic,
            payload,
            retain=False,
        )

        print(f"Test topic: {test_topic}")
        print(f"Message ID: {mid}")
        print("QoS 1 acknowledgement: OK")
        print("Retain disabled: OK")

    print("MQTT disconnect: OK")
    print("MQTT transport self-test passed.")


if __name__ == "__main__":
    selftest()
