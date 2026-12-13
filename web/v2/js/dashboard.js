"use strict";

const Dashboard = (() => {
    const VERSION = "0.1.7";

    const state = {
        period: "24h",
        groupKey: null,
        receiver: null,
        client: null,
        charts: null,
        map: null,
        countries: null,
        rendered: {},
        lastError: null,
        renderQueued: false
    };

    const byId = id => document.getElementById(id);

    function format(value, digits = 0, unit = "") {
        if (value == null || !Number.isFinite(value)) {
            return "–";
        }

        return value.toLocaleString("de-DE", {
            minimumFractionDigits: digits,
            maximumFractionDigits: digits
        }) + (unit ? ` ${unit}` : "");
    }

    function groupKey(group) {
        return JSON.stringify([
            group.receiver_id,
            group.antenna_id,
            group.mode,
            group.base_frequency_hz
        ]);
    }

    function groupLabel(group) {
        return [
            group.receiver_id,
            group.antenna_id,
            group.mode,
            format(group.base_frequency_hz / 1000, 0, "kHz")
        ].join(" | ");
    }

    function dataset(kind) {
        return state.receiver?.getDataset(kind, state.period);
    }

    function selectedGroup(snapshot) {
        return snapshot?.data?.groups?.find(
            group => groupKey(group) === state.groupKey
        ) ?? null;
    }

    function updateGroupSelector(snapshot) {
        const groups = snapshot?.data?.groups ?? [];
        const selector = byId("group-selector");

        const keys = groups.map(groupKey);

        if (!keys.includes(state.groupKey)) {
            state.groupKey = keys[0] ?? null;
        }

        const signature = JSON.stringify(
            groups.map(group => [
                groupKey(group),
                groupLabel(group)
            ])
        );

        if (selector.dataset.signature !== signature) {
            selector.replaceChildren();

            if (!groups.length) {
                selector.add(new Option("Keine Empfangsdaten", ""));
            }

            for (const group of groups) {
                selector.add(new Option(
                    groupLabel(group),
                    groupKey(group)
                ));
            }

            selector.dataset.signature = signature;
        }

        selector.disabled = !groups.length;
        selector.value = state.groupKey ?? "";
    }

    function renderSummary(group) {
        byId("hardware").textContent = group
            ? groupLabel(group)
            : "Keine Empfangsdaten";

        byId("metric-receptions").textContent =
            format(group?.receptions);

        byId("metric-locators").textContent =
            format(group?.locator_count);

        byId("metric-avg-distance").textContent =
            format(group?.avg_distance_km, 0, "km");

        byId("metric-max-distance").textContent =
            format(group?.max_distance_km, 0, "km");

        byId("metric-min-distance").textContent =
            format(group?.min_distance_km, 0, "km");

        byId("metric-snr").textContent =
            format(group?.avg_snr_db, 1, "dB");
    }

    function renderOnce(
        kind, snapshot, group, callback, dependency = null
    ) {
        const signature = JSON.stringify([
            state.period,
            state.groupKey,
            snapshot?.manifest?.snapshot ?? null,
            Boolean(group),
            dependency
        ]);

        if (state.rendered[kind] === signature) {
            return;
        }

        callback(group);

        state.rendered[kind] = signature;
    }

    function renderCountries(group) {
        if (!group || !group.locators?.length) {
            state.countries.showStatus(
                "Keine geografischen Empfangsdaten"
            );
            return;
        }

        if (state.map.countryState === "loading") {
            state.countries.showStatus(
                "Ländergeometrien werden geladen ..."
            );
            return;
        }

        if (state.map.countryState !== "ready") {
            state.countries.showStatus(
                "Ländergeometrien nicht verfügbar"
            );
            return;
        }

        try {
            state.countries.update(
                group,
                (lat, lon, entry) =>
                    state.map.resolveLocatorCountry(entry).country
            );
        } catch (error) {
            state.countries.showStatus(
                "Fehler in der Länderstatistik: " + error.message
            );

            console.error("FT8 Countries:", error);
        }
    }

    function render() {
        const summary = dataset("summary");
        const distribution = dataset("distribution");
        const map = dataset("map");

        if (summary) {
            updateGroupSelector(summary);
        }

        renderOnce(
            "summary",
            summary,
            selectedGroup(summary),
            renderSummary
        );

        renderOnce(
            "distribution",
            distribution,
            selectedGroup(distribution),
            group => state.charts.update(group)
        );

        renderOnce(
            "map",
            map,
            selectedGroup(map),
            group => state.map.update(group)
        );

        renderOnce(
            "countries",
            map,
            selectedGroup(map),
            renderCountries,
            state.map.countryState
        );

        renderStatus();
    }

    function queueRender() {
        if (state.renderQueued) return;

        state.renderQueued = true;

        requestAnimationFrame(() => {
            state.renderQueued = false;

            try {
                render();
            } catch (error) {
                handleError(error);
            }
        });
    }

    function ageText(timestamp) {
        const ms = Date.parse(timestamp);

        if (!Number.isFinite(ms)) return "–";

        const seconds = Math.max(
            0, Math.floor((Date.now() - ms) / 1000)
        );

        if (seconds < 60) return `${seconds} s`;

        if (seconds < 3600) {
            return `${Math.floor(seconds / 60)} min`;
        }

        return `${Math.floor(seconds / 3600)} h`;
    }

    function renderStatus() {
        if (!state.receiver) return;

        const status = state.receiver.getStatus();
        const stats = status.stats ?? {};

        const connection = byId("connection-status");

        connection.textContent = status.connected
            ? "MQTT verbunden"
            : "MQTT nicht verbunden";

        connection.classList.toggle(
            "connected", status.connected
        );

        connection.classList.toggle(
            "disconnected", !status.connected
        );

        const summary = dataset("summary");
        const distribution = dataset("distribution");
        const map = dataset("map");

        const available = Object.values(
            status.datasets ?? {}
        ).filter(item => item.available).length;

        const rows = [
            ["Dashboard-Version", VERSION],
            ["MQTT", status.connected ? "Verbunden" : "Getrennt"],
            ["Verifizierte Datensätze", `${available} / 15`],
            ["Abgeschlossene Snapshots", format(stats.completed)],
            ["Empfangene Chunks", format(stats.chunks)],
            ["Empfangene Daten", format(
                (stats.bytes ?? 0) / 1048576, 2, "MiB"
            )],
            ["Abgelehnte Snapshots", format(stats.rejected)],
            ["Zeitüberschreitungen", format(stats.timeouts)],
            ["MQTT-Verbindungen", format(stats.connections)],
            ["Verbindungsabbrüche", format(stats.disconnections)],
            ["Alter der Kennzahlen",
                ageText(summary?.data?.until_utc)],
            ["Alter der Diagramme",
                ageText(distribution?.data?.until_utc)],
            ["Alter der Karte",
                ageText(map?.data?.until_utc)],
            ["Letzter Fehler", state.lastError ?? "Keiner"]
        ];

        const container = byId("receiver-status");
        const fragment = document.createDocumentFragment();

        for (const [label, value] of rows) {
            const dt = document.createElement("dt");
            const dd = document.createElement("dd");

            dt.textContent = label;
            dd.textContent = value;

            fragment.append(dt, dd);
        }

        container.replaceChildren(fragment);

        const timestamp = summary?.data?.until_utc;

        byId("last-update").textContent = timestamp
            ? `Datenstand: ${
                new Date(timestamp).toLocaleString("de-DE")
              } | Alter: ${ageText(timestamp)}`
            : "Noch keine validierten Daten";
    }

    function handleError(error, key = "") {
        state.lastError = [
            key,
            error?.message ?? String(error)
        ].filter(Boolean).join(": ");

        console.error("FT8 Dashboard:", state.lastError);

        renderStatus();
    }

    function bindControls() {
        document.querySelectorAll("[data-period]").forEach(button => {
            button.addEventListener("click", () => {
                state.period = button.dataset.period;

                document.querySelectorAll("[data-period]")
                    .forEach(item => {
                        item.classList.toggle(
                            "active",
                            item.dataset.period === state.period
                        );
                    });

                queueRender();
            });
        });

        byId("group-selector").addEventListener("change", event => {
            state.groupKey = event.target.value || null;
            queueRender();
        });
    }

    function start() {
        state.charts = new DashboardCharts();
        state.countries = new DashboardCountries();
        state.map = new DashboardMap(queueRender);

        bindControls();

        const protocol = location.protocol === "https:"
            ? "wss:" : "ws:";

        const url = `${protocol}//${location.hostname}:9001/mqtt`;

        const clientId = "ft8-v2-web-" +
            Date.now().toString(36) + "-" +
            Math.random().toString(36).slice(2, 10);

        state.client = mqtt.connect(url, {
            protocolVersion: 5,
            clientId,
            clean: true,
            resubscribe: false,
            reconnectPeriod: 3000,
            connectTimeout: 10000,
            keepalive: 30
        });

        state.receiver = new SnapshotReceiver(state.client, {
            onUpdate: () => queueRender(),
            onStatus: () => queueRender(),
            onError: handleError
        });

        queueRender();

        const timer = setInterval(renderStatus, 1000);

        window.addEventListener("pagehide", event => {
            if (event.persisted) return;

            clearInterval(timer);

            state.receiver.dispose();
            state.client.end(true);
            state.charts.dispose();
            state.map.dispose();
        }, {once: true});

        console.info(`FT8 Analytics V2 Dashboard ${VERSION}`);
    }

    return {start};
})();

document.addEventListener("DOMContentLoaded", Dashboard.start);
