"use strict";

// FT8 Analytics V2 - Independent snapshot decoder
// Version 0.1.0

const SNAPSHOT_VERSION = "0.1.0";

const snapshotHash =
    typeof module !== "undefined" && module.exports
        ? require("./sha256.js").sha256
        : sha256;

class SnapshotDecoder {

    constructor(manifest, options = {}) {
        this.maxPayload = options.maxPayload ?? 4096;
        this.maxChunks = options.maxChunks ?? 16384;
        this.maxBytes = options.maxBytes ?? 32 * 1024 * 1024;

        this.manifest = Object.freeze({ ...manifest });
        this.chunks = new Map();
        this.failed = false;
        this.result = null;

        this.encoder = new TextEncoder();
        this.decoder = new TextDecoder("utf-8", {
            fatal: true,
            ignoreBOM: true
        });

        this.validateManifest();
    }

    validateManifest() {
        const m = this.manifest;

        if (m.publisher_version !== "0.2.0")
            throw new Error("Unsupported publisher version");

        if (typeof m.snapshot !== "string" ||
            m.snapshot.length === 0)
            throw new Error("Invalid snapshot ID");

        if (!["a", "b"].includes(m.slot))
            throw new Error("Invalid slot");

        if (!["1h", "24h", "7d", "30d", "all"].includes(m.period))
            throw new Error("Invalid period");

        if (!["summary", "distribution", "map"].includes(m.kind))
            throw new Error("Invalid dataset kind");

        if (!Number.isSafeInteger(m.chunks) ||
            m.chunks < 1 ||
            m.chunks > this.maxChunks)
            throw new Error("Invalid chunk count");

        if (!Number.isSafeInteger(m.bytes) ||
            m.bytes < 1 ||
            m.bytes > this.maxBytes ||
            m.bytes > m.chunks * this.maxPayload)
            throw new Error("Invalid dataset size");

        for (const key of ["sha256", "data_sha256"]) {
            if (typeof m[key] !== "string" ||
                !/^[0-9a-f]{64}$/.test(m[key]))
                throw new Error("Invalid hash: " + key);
        }
    }

    addChunk(index, payload) {
        if (this.failed)
            throw new Error("Snapshot already rejected");

        try {
            return this.acceptChunk(index, payload);
        } catch (error) {
            this.failed = true;
            this.result = null;
            this.chunks.clear();
            throw error;
        }
    }

    acceptChunk(index, payload) {
        const m = this.manifest;

        if (!Number.isSafeInteger(index) ||
            index < 0 ||
            index >= m.chunks)
            throw new Error("Invalid chunk index");

        if (!(payload instanceof Uint8Array))
            throw new Error("Payload must contain raw bytes");

        const raw = Uint8Array.from(payload);

        if (raw.length < 1 ||
            raw.length > this.maxPayload)
            throw new Error("Invalid payload size");

        const item = JSON.parse(this.decoder.decode(raw));

        if (!item || typeof item !== "object")
            throw new Error("Invalid chunk structure");

        if (item.snapshot !== m.snapshot ||
            item.period !== m.period ||
            item.kind !== m.kind ||
            item.index !== index ||
            typeof item.data !== "string")
            throw new Error("Chunk metadata mismatch");

        const previous = this.chunks.get(index);

        if (previous) {
            const identical =
                previous.raw.length === raw.length &&
                previous.raw.every((b, i) => b === raw[i]);

            if (!identical)
                throw new Error("Conflicting duplicate chunk");

            return this.result !== null;
        }

        this.chunks.set(index, {
            raw,
            data: item.data
        });

        if (this.chunks.size === m.chunks) {
            this.result = this.reconstruct();
            return true;
        }

        return false;
    }

    reconstruct() {
        const m = this.manifest;

        if (this.chunks.size !== m.chunks)
            throw new Error("Incomplete snapshot");

        const ordered = [];

        for (let i = 0; i < m.chunks; i++) {
            const chunk = this.chunks.get(i);

            if (!chunk)
                throw new Error("Missing chunk: " + i);

            ordered.push(chunk);
        }

        const total = ordered.reduce(
            (sum, chunk) => sum + chunk.raw.length, 0
        );

        const combined = new Uint8Array(total);
        let offset = 0;

        for (const chunk of ordered) {
            combined.set(chunk.raw, offset);
            offset += chunk.raw.length;
        }

        if (snapshotHash(combined) !== m.sha256)
            throw new Error("Chunk SHA256 mismatch");

        const text = ordered.map(
            chunk => chunk.data
        ).join("");

        const bytes = this.encoder.encode(text);

        if (bytes.length !== m.bytes)
            throw new Error("Dataset byte count mismatch");

        if (snapshotHash(bytes) !== m.data_sha256)
            throw new Error("Dataset SHA256 mismatch");

        const data = JSON.parse(text);

        if (!data ||
            typeof data !== "object" ||
            Array.isArray(data) ||
            data.period !== m.period ||
            !Array.isArray(data.groups))
            throw new Error("Invalid dataset structure");

        return data;
    }

    get progress() {
        return {
            received: this.chunks.size,
            expected: this.manifest.chunks,
            complete: this.result !== null,
            failed: this.failed
        };
    }
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        SnapshotDecoder,
        SNAPSHOT_VERSION
    };
}
