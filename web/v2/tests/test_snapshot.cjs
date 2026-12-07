"use strict";

const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const { SnapshotDecoder } = require("../js/snapshot.js");

const hash = data =>
    crypto.createHash("sha256").update(data).digest("hex");

const original = {
    period: "24h",
    groups: [
        {
            receiver_id: "rsp1b-01",
            antenna_id: "mla30plus-01",
            mode: "FT8",
            base_frequency_hz: 7074000,
            text: 'Grüße aus Hattingen € 日本語 🌍 "Test" '.repeat(300),
            values: Array.from({length: 1000}, (_, i) => i)
        }
    ]
};

function makeDataset(data = original) {
    const text = JSON.stringify(data);
    const chars = Array.from(text);
    const chunks = [];

    for (let i = 0; i < chars.length; i += 500) {
        chunks.push(Buffer.from(JSON.stringify({
            snapshot: "test-snapshot",
            period: "24h",
            kind: "map",
            index: chunks.length,
            data: chars.slice(i, i + 500).join("")
        })));
    }

    return {
        chunks,
        manifest: {
            publisher_version: "0.2.0",
            snapshot: "test-snapshot",
            period: "24h",
            kind: "map",
            slot: "a",
            chunks: chunks.length,
            bytes: Buffer.byteLength(text),
            sha256: hash(Buffer.concat(chunks)),
            data_sha256: hash(Buffer.from(text))
        }
    };
}

function feed(decoder, chunks) {
    chunks.forEach((chunk, index) =>
        decoder.addChunk(index, chunk));
}

function modifyChunk(raw, changes) {
    return Buffer.from(JSON.stringify({
        ...JSON.parse(raw.toString("utf8")),
        ...changes
    }));
}

let passed = 0;

function test(name, fn) {
    fn();
    passed++;
    console.log("PASS  " + name);
}

const {manifest, chunks} = makeDataset();

test("Correct reconstruction", () => {
    const d = new SnapshotDecoder(manifest);
    feed(d, chunks);
    assert.deepEqual(d.result, original);
    assert.equal(d.progress.complete, true);
});

test("Reverse chunk order", () => {
    const d = new SnapshotDecoder(manifest);
    for (let i = chunks.length - 1; i >= 0; i--)
        d.addChunk(i, chunks[i]);
    assert.deepEqual(d.result, original);
});

test("Identical duplicate", () => {
    const d = new SnapshotDecoder(manifest);
    d.addChunk(0, chunks[0]);
    d.addChunk(0, chunks[0]);
    assert.equal(d.progress.received, 1);
    feed(d, chunks);
    assert.deepEqual(d.result, original);
});

test("Conflicting duplicate", () => {
    const d = new SnapshotDecoder(manifest);
    d.addChunk(0, chunks[0]);
    assert.throws(() =>
        d.addChunk(0, modifyChunk(chunks[0], {
            data: "Corrupted"
        })), /Conflicting duplicate/);
    assert.equal(d.progress.failed, true);
    assert.equal(d.result, null);
});

test("Missing final chunk", () => {
    const d = new SnapshotDecoder(manifest);
    feed(d, chunks.slice(0, -1));
    assert.equal(d.result, null);
    assert.equal(d.progress.complete, false);
    assert.equal(d.progress.failed, false);
});

for (const [field, value] of [
    ["snapshot", "wrong-snapshot"],
    ["period", "7d"],
    ["kind", "summary"],
    ["index", 999],
    ["data", 123]
]) {
    test("Invalid chunk field: " + field, () => {
        const d = new SnapshotDecoder(manifest);
        assert.throws(() =>
            d.addChunk(0, modifyChunk(chunks[0], {
                [field]: value
            })), /metadata mismatch/);
    });
}

for (const [field, value] of [
    ["publisher_version", "99.0.0"],
    ["snapshot", ""],
    ["slot", "c"],
    ["period", "invalid"],
    ["kind", "invalid"],
    ["chunks", 0],
    ["chunks", 16385],
    ["bytes", 0],
    ["bytes", 33554433],
    ["sha256", "invalid"],
    ["data_sha256", "invalid"]
]) {
    test("Invalid manifest field: " + field, () => {
        assert.throws(() =>
            new SnapshotDecoder({
                ...manifest,
                [field]: value
            }));
    });
}

test("Chunk SHA256 mismatch", () => {
    const d = new SnapshotDecoder({
        ...manifest,
        sha256: "0".repeat(64)
    });
    assert.throws(() => feed(d, chunks),
        /Chunk SHA256 mismatch/);
});

test("Dataset SHA256 mismatch", () => {
    const d = new SnapshotDecoder({
        ...manifest,
        data_sha256: "0".repeat(64)
    });
    assert.throws(() => feed(d, chunks),
        /Dataset SHA256 mismatch/);
});

test("Incorrect dataset byte count", () => {
    const d = new SnapshotDecoder({
        ...manifest,
        bytes: manifest.bytes - 1
    });
    assert.throws(() => feed(d, chunks),
        /byte count mismatch/);
});

test("Oversized MQTT payload", () => {
    const d = new SnapshotDecoder(manifest);
    assert.throws(() =>
        d.addChunk(0, Buffer.alloc(4097)),
        /Invalid payload size/);
});

test("Invalid UTF-8", () => {
    const d = new SnapshotDecoder(manifest);
    assert.throws(() =>
        d.addChunk(0, Buffer.from([0xff, 0xfe])));
});

test("Invalid JSON", () => {
    const d = new SnapshotDecoder(manifest);
    assert.throws(() =>
        d.addChunk(0, Buffer.from("{invalid")));
});

test("Out-of-range index", () => {
    const d = new SnapshotDecoder(manifest);
    assert.throws(() =>
        d.addChunk(manifest.chunks, chunks[0]),
        /Invalid chunk index/);
});

test("Rejected snapshot stays rejected", () => {
    const d = new SnapshotDecoder(manifest);
    assert.throws(() => d.addChunk(-1, chunks[0]));
    assert.throws(() => d.addChunk(0, chunks[0]),
        /already rejected/);
    assert.equal(d.result, null);
});

test("Invalid reconstructed structure", () => {
    const bad = makeDataset({
        period: "24h",
        groups: null
    });
    const d = new SnapshotDecoder(bad.manifest);
    assert.throws(() => feed(d, bad.chunks),
        /Invalid dataset structure/);
});

test("Valid empty group list", () => {
    const empty = makeDataset({
        period: "24h",
        groups: []
    });
    const d = new SnapshotDecoder(empty.manifest);
    feed(d, empty.chunks);
    assert.deepEqual(d.result, {
        period: "24h",
        groups: []
    });
});

test("Raw byte preservation", () => {
    const d = new SnapshotDecoder(manifest);
    const copy = Buffer.from(chunks[0]);
    d.addChunk(0, copy);
    copy.fill(0);
    for (let i = 1; i < chunks.length; i++)
        d.addChunk(i, chunks[i]);
    assert.deepEqual(d.result, original);
});

console.log(`\nSnapshot decoder validation: ${passed}/32 PASS`);
assert.equal(passed, 32);
