"use strict";

// FT8 Analytics V2 - Persistent MQTT receiver
// Version 0.1.0

const RECEIVER_VERSION = "0.1.0";

const ReceiverDecoder =
    typeof module !== "undefined" && module.exports
        ? require("./snapshot.js").SnapshotDecoder
        : SnapshotDecoder;

class SnapshotReceiver {

    constructor(client, options = {}) {
        this.client = client;
        this.base = options.base ?? "sdrangel/ft8/v2";

        this.periods = ["1h", "24h", "7d", "30d", "all"];
        this.kinds = ["summary", "distribution", "map"];

        this.onUpdate = options.onUpdate ?? (() => {});
        this.onStatus = options.onStatus ?? (() => {});
        this.onError = options.onError ?? (() => {});

        this.timeoutMs = options.timeoutMs ?? 10000;
        this.connected = false;
        this.generation = 0;
        this.states = new Map();

        this.stats = {
            manifests: 0,
            chunks: 0,
            bytes: 0,
            completed: 0,
            rejected: 0,
            ignored: 0,
            duplicates: 0,
            timeouts: 0,
            connections: 0,
            disconnections: 0
        };

        for (const kind of this.kinds) {
            for (const period of this.periods) {
                this.states.set(`${kind}/${period}`, {
                    pending: null,
                    valid: null,
                    topics: [],
                    timer: null,
                    error: null,
                    verifiedAt: null
                });
            }
        }

        this.handlers = {
            connect: () => this.handleConnect(),
            close: () => this.handleClose(),
            message: (topic, payload) =>
                this.handleMessage(topic, payload),
            error: error => this.onError(error)
        };

        for (const [event, handler] of
            Object.entries(this.handlers)) {
            client.on(event, handler);
        }

        if (client.connected)
            this.handleConnect();
    }

    handleConnect() {
        this.connected = true;
        this.generation++;
        this.stats.connections++;

        const generation = this.generation;

        const topics = [...this.states.keys()].map(
            key => `${this.base}/${key}/manifest`
        );

        this.subscribe(topics, error => {
            if (generation !== this.generation) return;
            if (error) this.onError(error);
        });

        this.onStatus(this.getStatus());
    }

    handleClose() {
        if (this.connected)
            this.stats.disconnections++;

        this.connected = false;
        this.generation++;

        for (const state of this.states.values()) {
            this.clearTimer(state);
            state.pending = null;
            state.topics = [];
        }

        this.onStatus(this.getStatus());
    }

    subscribe(topics, callback) {
        this.client.subscribe(topics, {qos: 1},
            (error, granted) => {
                if (error) return callback(error);

                if (!granted ||
                    granted.length !== topics.length ||
                    granted.some(g => g.qos > 2)) {
                    return callback(
                        new Error("Subscription rejected")
                    );
                }

                callback(null);
            }
        );
    }

    clearTimer(state) {
        if (state.timer !== null) {
            clearTimeout(state.timer);
            state.timer = null;
        }
    }

    unsubscribe(topics) {
        if (!topics.length || !this.connected) return;

        this.client.unsubscribe(topics, error => {
            if (error) this.onError(error);
        });
    }

    cancelPending(state) {
        this.clearTimer(state);

        const topics = state.topics;

        state.pending = null;
        state.topics = [];

        this.unsubscribe(topics);
    }

    reject(key, state, error) {
        this.cancelPending(state);

        state.error = error.message;
        this.stats.rejected++;

        this.onError(error, key);
        this.onStatus(this.getStatus());
    }

    handleManifest(key, state, payload) {
        this.stats.manifests++;

        const manifest = JSON.parse(
            new TextDecoder("utf-8", {
                fatal: true
            }).decode(payload)
        );

        const [kind, period] = key.split("/");

        if (manifest.kind !== kind ||
            manifest.period !== period) {
            throw new Error("Manifest topic mismatch");
        }

        const decoder = new ReceiverDecoder(manifest);

        if (state.pending?.manifest.snapshot ===
            manifest.snapshot) {
            this.stats.duplicates++;
            return;
        }

        if (state.valid?.manifest.snapshot ===
            manifest.snapshot) {
            this.cancelPending(state);
            state.error = null;
            this.stats.duplicates++;
            this.onStatus(this.getStatus());
            return;
        }

        this.cancelPending(state);

        state.pending = decoder;
        state.error = null;

        state.topics = Array.from(
            {length: manifest.chunks},
            (_, i) =>
                `${this.base}/${key}/${manifest.slot}/${i}`
        );

        state.timer = setTimeout(() => {
            if (state.pending !== decoder) return;

            this.stats.timeouts++;
            this.reject(key, state,
                new Error("Snapshot reception timeout"));
        }, this.timeoutMs);

        this.subscribe(state.topics, error => {
            if (state.pending !== decoder) return;
            if (error) this.reject(key, state, error);
        });

        this.onStatus(this.getStatus());
    }

    handleChunk(key, state, slot, indexText, payload) {
        const decoder = state.pending;

        if (!decoder ||
            decoder.manifest.slot !== slot ||
            !/^(0|[1-9]\d*)$/.test(indexText) ||
            payload.length === 0) {
            this.stats.ignored++;
            return;
        }

        const index = Number(indexText);

        if (!Number.isSafeInteger(index) ||
            index >= decoder.manifest.chunks) {
            this.stats.ignored++;
            return;
        }

        if (payload.length > decoder.maxPayload)
            throw new Error("Oversized chunk");

        const item = JSON.parse(
            new TextDecoder("utf-8", {
                fatal: true
            }).decode(payload)
        );

        if (item?.snapshot !== decoder.manifest.snapshot) {
            this.stats.ignored++;
            return;
        }

        if (decoder.chunks.has(index))
            this.stats.duplicates++;

        this.stats.chunks++;
        this.stats.bytes += payload.length;

        if (!decoder.addChunk(index, payload))
            return;

        const valid = {
            manifest: decoder.manifest,
            data: decoder.result,
            verifiedAt: Date.now()
        };

        this.cancelPending(state);

        state.valid = valid;
        state.verifiedAt = valid.verifiedAt;
        state.error = null;

        this.stats.completed++;

        this.onUpdate(key, valid);
        this.onStatus(this.getStatus());
    }

    handleMessage(topic, payload) {
        if (!this.connected ||
            !topic.startsWith(this.base + "/"))
            return;

        const parts = topic.slice(
            this.base.length + 1
        ).split("/");

        const [kind, period, slot, index] = parts;
        const key = `${kind}/${period}`;
        const state = this.states.get(key);

        if (!state) return;

        try {
            if (parts.length === 3 &&
                slot === "manifest") {
                this.handleManifest(key, state, payload);
            } else if (parts.length === 4) {
                this.handleChunk(
                    key, state, slot, index, payload
                );
            }
        } catch (error) {
            this.reject(key, state, error);
        }
    }

    getDataset(kind, period) {
        return this.states.get(
            `${kind}/${period}`
        )?.valid ?? null;
    }

    getStatus() {
        const datasets = {};

        for (const [key, state] of this.states) {
            datasets[key] = {
                available: state.valid !== null,
                pending: state.pending !== null,
                snapshot:
                    state.valid?.manifest.snapshot ?? null,
                slot:
                    state.valid?.manifest.slot ?? null,
                verifiedAt: state.verifiedAt,
                ageMs: state.verifiedAt === null
                    ? null
                    : Date.now() - state.verifiedAt,
                progress:
                    state.pending?.progress ?? null,
                error: state.error
            };
        }

        return {
            connected: this.connected,
            version: RECEIVER_VERSION,
            stats: {...this.stats},
            datasets
        };
    }

    dispose() {
        for (const state of this.states.values())
            this.cancelPending(state);

        this.unsubscribe(
            [...this.states.keys()].map(
                key => `${this.base}/${key}/manifest`
            )
        );

        for (const [event, handler] of
            Object.entries(this.handlers)) {
            this.client.removeListener(event, handler);
        }

        this.connected = false;
        this.generation++;
    }
}

if (typeof module !== "undefined" && module.exports) {
    module.exports = {
        SnapshotReceiver,
        RECEIVER_VERSION
    };
}
