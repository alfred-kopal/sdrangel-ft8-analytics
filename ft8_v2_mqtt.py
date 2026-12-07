#!/usr/bin/env python3
"""Confirmed MQTT transport for FT8 Analytics V2."""

import threading
import uuid

import paho.mqtt.client as mqtt

from ft8_config import CONFIG, BROKER, PORT

CFG = CONFIG["mqtt_v2"]


class MQTTTransport:

    def __init__(self):
        self.connected = threading.Event()
        self.connect_error = None

        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=CFG["client_id"],
            protocol=mqtt.MQTTv311,
            reconnect_on_failure=False,
        )

        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect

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
