"use strict";

const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const { EventEmitter } = require("node:events");
const { SnapshotReceiver } = require("../js/receiver.js");

const BASE = "sdrangel/ft8/v2";
const KEY = "map/24h";
const TOPIC = `${BASE}/${KEY}`;

const hash = data =>
    crypto.createHash("sha256").update(data).digest("hex");

class FakeClient extends EventEmitter {
    constructor() {
        super();
        this.connected = false;
        this.subscriptions = new Set();
        this.subscribeCalls = 0;
        this.unsubscribeCalls = 0;
        this.failSubscription = false;
    }

    subscribe(topics, options, callback) {
        this.subscribeCalls++;

        if (this.failSubscription) {
            callback(new Error("Simulated subscription failure"));
            return;
        }

        for (const topic of topics)
            this.subscriptions.add(topic);

        callback(null, topics.map(topic => ({
            topic,
            qos: options.qos
        })));
    }

    unsubscribe(topics, callback) {
        this.unsubscribeCalls++;

        for (const topic of topics)
            this.subscriptions.delete(topic);

        callback(null);
    }

    connect() {
        this.connected = true;
        this.emit("connect");
    }

    disconnect() {
        this.connected = false;
        this.subscriptions.clear();
        this.emit("close");
    }

    deliver(topic, payload) {
        this.emit("message", topic, payload);
    }
}

function makeDataset(snapshot, slot, value) {
    const data = {
        period: "24h",
        groups: [{value, text: "Grüße aus Hattingen"}]
    };

    const text = JSON.stringify(data);
    const parts = [
        text.slice(0, 20),
        text.slice(20)
    ];

    const chunks = parts.map((part, index) =>
        Buffer.from(JSON.stringify({
            snapshot,
            period: "24h",
            kind: "map",
            index,
            data: part
        }))
    );

    return {
        data,
        chunks,
        manifest: {
            publisher_version: "0.2.0",
            snapshot,
            period: "24h",
            kind: "map",
            slot,
            chunks: chunks.length,
            bytes: Buffer.byteLength(text),
            sha256: hash(Buffer.concat(chunks)),
            data_sha256: hash(Buffer.from(text))
        }
    };
}

function manifest(client, dataset) {
    client.deliver(
        `${TOPIC}/manifest`,
        Buffer.from(JSON.stringify(dataset.manifest))
    );
}

function chunk(client, dataset, index) {
    client.deliver(
        `${TOPIC}/${dataset.manifest.slot}/${index}`,
        dataset.chunks[index]
    );
}

function send(client, dataset) {
    manifest(client, dataset);

    dataset.chunks.forEach((_, index) =>
        chunk(client, dataset, index));
}

function setup(timeoutMs = 10000) {
    const client = new FakeClient();
    const updates = [];
    const errors = [];

    const receiver = new SnapshotReceiver(client, {
        timeoutMs,
        onUpdate: (key, value) =>
            updates.push({key, value}),
        onError: (error, key) =>
            errors.push({error, key})
    });

    client.connect();

    return {client, receiver, updates, errors};
}

const first = makeDataset("snapshot-1", "a", 100);
const second = makeDataset("snapshot-2", "b", 200);
const third = makeDataset("snapshot-3", "a", 300);

let passed = 0;

async function test(name, fn, timeoutMs) {
    const context = setup(timeoutMs);

    try {
        await fn(context);
        passed++;
        console.log("PASS  " + name);
    } finally {
        context.receiver.dispose();
    }
}

async function main() {

    await test("Initial manifest subscriptions", ({client}) => {
        assert.equal(client.subscriptions.size, 15);
    });

    await test("First valid snapshot", ({client, receiver}) => {
        send(client, first);
        assert.deepEqual(
            receiver.getDataset("map", "24h").data,
            first.data
        );
    });

    await test("Chunk subscription cleanup", ({client}) => {
        send(client, first);
        assert.equal(client.subscriptions.size, 15);
        assert.ok(client.unsubscribeCalls > 0);
    });

    await test("Slot A to B", ({client, receiver}) => {
        send(client, first);
        send(client, second);

        assert.equal(
            receiver.getDataset("map", "24h").manifest.slot,
            "b"
        );
    });

    await test("Slot B to A", ({client, receiver}) => {
        send(client, first);
        send(client, second);
        send(client, third);

        assert.deepEqual(
            receiver.getDataset("map", "24h").data,
            third.data
        );
    });

    await test("Previous snapshot during transfer",
        ({client, receiver}) => {
            send(client, first);
            manifest(client, second);
            chunk(client, second, 0);

            assert.deepEqual(
                receiver.getDataset("map", "24h").data,
                first.data
            );

            chunk(client, second, 1);

            assert.deepEqual(
                receiver.getDataset("map", "24h").data,
                second.data
            );
        }
    );

    await test("Duplicate manifest",
        ({client, receiver, updates}) => {
            send(client, first);
            manifest(client, first);

            assert.equal(updates.length, 1);
            assert.equal(
                receiver.getStatus().stats.duplicates, 1
            );
        }
    );

    await test("Duplicate chunk", ({client, receiver}) => {
        manifest(client, first);
        chunk(client, first, 0);
        chunk(client, first, 0);
        chunk(client, first, 1);

        assert.equal(receiver.getStatus().stats.duplicates, 1);
        assert.equal(receiver.getStatus().stats.completed, 1);
    });

    await test("Foreign snapshot ignored",
        ({client, receiver}) => {
            manifest(client, third);
            chunk(client, first, 0);

            assert.equal(receiver.getStatus().stats.ignored, 1);

            chunk(client, third, 0);
            chunk(client, third, 1);

            assert.deepEqual(
                receiver.getDataset("map", "24h").data,
                third.data
            );
        }
    );

    await test("Obsolete slot ignored", ({client, receiver}) => {
        manifest(client, second);
        chunk(client, first, 0);

        assert.equal(receiver.getStatus().stats.ignored, 1);
    });

    await test("Empty tombstone ignored", ({client, receiver}) => {
        manifest(client, second);
        client.deliver(`${TOPIC}/b/0`, Buffer.alloc(0));

        assert.equal(receiver.getStatus().stats.ignored, 1);
    });

    await test("Corrupted snapshot preserves valid data",
        ({client, receiver, errors}) => {
            send(client, first);

            manifest(client, {
                ...second,
                manifest: {
                    ...second.manifest,
                    sha256: "0".repeat(64)
                }
            });

            chunk(client, second, 0);
            chunk(client, second, 1);

            assert.equal(errors.length, 1);
            assert.equal(receiver.getStatus().stats.rejected, 1);

            assert.deepEqual(
                receiver.getDataset("map", "24h").data,
                first.data
            );
        }
    );

    await test("Disconnect preserves valid data",
        ({client, receiver}) => {
            send(client, first);
            client.disconnect();

            assert.equal(receiver.getStatus().connected, false);

            assert.deepEqual(
                receiver.getDataset("map", "24h").data,
                first.data
            );
        }
    );

    await test("Disconnect cancels pending transfer",
        ({client, receiver}) => {
            manifest(client, first);
            chunk(client, first, 0);
            client.disconnect();

            assert.equal(
                receiver.getStatus().datasets[KEY].pending,
                false
            );
        }
    );

    await test("Reconnect restores subscriptions",
        ({client, receiver}) => {
            client.disconnect();
            client.connect();

            assert.equal(client.subscriptions.size, 15);
            assert.equal(receiver.getStatus().stats.connections, 2);
            assert.equal(receiver.getStatus().stats.disconnections, 1);
        }
    );

    await test("Reconnect receives new snapshot",
        ({client, receiver}) => {
            send(client, first);
            client.disconnect();
            client.connect();
            send(client, second);

            assert.deepEqual(
                receiver.getDataset("map", "24h").data,
                second.data
            );
        }
    );

    await test("Subscription failure preserves data",
        ({client, receiver, errors}) => {
            send(client, first);
            client.failSubscription = true;
            manifest(client, second);

            assert.equal(errors.length, 1);

            assert.deepEqual(
                receiver.getDataset("map", "24h").data,
                first.data
            );
        }
    );

    await test("Timeout preserves last valid snapshot",
        async ({client, receiver, errors}) => {
            send(client, first);
            manifest(client, second);
            chunk(client, second, 0);

            await new Promise(resolve =>
                setTimeout(resolve, 100));

            assert.equal(receiver.getStatus().stats.timeouts, 1);
            assert.equal(errors.length, 1);

            assert.deepEqual(
                receiver.getDataset("map", "24h").data,
                first.data
            );

            assert.equal(client.subscriptions.size, 15);
        }, 25
    );

    await test("Dispose removes subscriptions and listeners",
        ({client, receiver}) => {
            manifest(client, first);
            receiver.dispose();

            assert.equal(client.subscriptions.size, 0);
            assert.equal(client.listenerCount("message"), 0);
            assert.equal(client.listenerCount("connect"), 0);
            assert.equal(client.listenerCount("close"), 0);
            assert.equal(client.listenerCount("error"), 0);
        }
    );

    assert.equal(passed, 19);
    console.log(`\nReceiver validation: ${passed}/19 PASS`);
}

main().catch(error => {
    console.error(error);
    process.exitCode = 1;
});
