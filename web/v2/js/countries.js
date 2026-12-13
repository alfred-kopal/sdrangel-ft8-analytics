"use strict";

class DashboardCountries {

    constructor() {
        this.summary = document.getElementById("country-summary");
        this.chart = document.getElementById("country-chart");
        this.table = document.getElementById("country-table");
        this.status = document.getElementById("country-status");

        this.result = null;
        this.sortKey = "receptions";
        this.sortDescending = true;

        this.columns = [
            ["country", "Land"],
            ["receptions", "Telegramme"],
            ["percentage", "Anteil %", 1],
            ["locator_count", "Locator"],
            ["avg_snr_db", "Ø SNR dB", 1],
            ["min_snr_db", "Min. SNR dB", 1],
            ["max_snr_db", "Max. SNR dB", 1],
            ["avg_distance_km", "Ø km"],
            ["min_distance_km", "Min. km"],
            ["max_distance_km", "Max. km"],
            ["first_seen_utc", "Erster RX UTC"],
            ["last_seen_utc", "Letzter RX UTC"]
        ];
    }

    format(value, digits = 0) {
        if (!Number.isFinite(value)) return "–";

        return value.toLocaleString("de-DE", {
            minimumFractionDigits: digits,
            maximumFractionDigits: digits
        });
    }

    showStatus(message) {
        this.result = null;
        this.summary.replaceChildren();
        this.chart.replaceChildren();
        this.table.replaceChildren();
        this.status.textContent = message;
    }

    update(group, countryAt) {
        if (!group || !group.locators?.length) {
            this.showStatus("Keine geografischen Empfangsdaten");
            return;
        }

        this.result = DashboardCountries.aggregate(
            group, countryAt
        );

        this.renderSummary();
        this.renderChart();
        this.renderTable();

        this.status.textContent =
            "Geografische Zuordnung anhand des Locator-Mittelpunkts " +
            "oder der eindeutigen Flächenüberschneidung. " +
            "Anteile bezogen auf alle Telegramme mit Sender-Locator " +
            "im ausgewählten Kartendatensatz. Keine DXCC-Zuordnung.";
    }

    renderSummary() {
        const r = this.result;

        const metrics = [
            ["Empfangene Länder", this.format(r.country_count)],
            ["Telegramme mit Locator", this.format(r.total_receptions)],
            ["Geografisch zugeordnet", this.format(r.assigned_receptions)],
            ["Nicht eindeutig zugeordnet", this.format(r.unassigned_receptions)],
            ["Zuordnungsquote",
                this.format(r.coverage_percentage, 1) + " %"]
        ];

        const fragment = document.createDocumentFragment();

        for (const [label, value] of metrics) {
            const item = document.createElement("article");
            item.className = "metric";

            const caption = document.createElement("span");
            caption.textContent = label;

            const number = document.createElement("strong");
            number.textContent = value;

            item.append(caption, number);
            fragment.appendChild(item);
        }

        this.summary.replaceChildren(fragment);
    }

    renderChart() {
        const rows = this.result.rows
            .filter(row => row.assigned)
            .sort((a, b) => b.receptions - a.receptions)
            .slice(0, 10);

        const maximum = rows[0]?.receptions ?? 1;
        const fragment = document.createDocumentFragment();

        for (const row of rows) {
            const item = document.createElement("div");
            item.className = "country-bar-row";

            const label = document.createElement("span");
            label.className = "country-bar-label";
            label.textContent = row.country;

            const track = document.createElement("div");
            track.className = "country-bar-track";
            track.setAttribute("aria-hidden", "true");

            const bar = document.createElement("div");
            bar.className = "country-bar-fill";
            bar.style.width =
                `${100 * row.receptions / maximum}%`;

            track.appendChild(bar);

            const value = document.createElement("span");
            value.className = "country-bar-value";
            value.textContent =
                `${this.format(row.receptions)} ` +
                `(${this.format(row.percentage, 1)} %)`;

            item.append(label, track, value);
            fragment.appendChild(item);
        }

        if (!rows.length) {
            fragment.appendChild(document.createTextNode(
                "Keine eindeutig zugeordneten Länder"
            ));
        }

        this.chart.replaceChildren(fragment);
    }

    sortedRows() {
        const key = this.sortKey;
        const direction = this.sortDescending ? -1 : 1;

        return [...this.result.rows].sort((a, b) => {
            if (a.assigned !== b.assigned) {
                return Number(b.assigned) - Number(a.assigned);
            }

            const x = a[key];
            const y = b[key];

            if (x == null && y == null) return 0;
            if (x == null) return 1;
            if (y == null) return -1;

            const comparison = typeof x === "number"
                ? x - y
                : String(x).localeCompare(String(y), "de");

            return direction * comparison ||
                a.country.localeCompare(b.country, "de");
        });
    }

    renderTable() {
        const head = document.createElement("thead");
        const header = head.insertRow();

        for (const [key, label] of this.columns) {
            const th = document.createElement("th");
            th.scope = "col";

            const selected = this.sortKey === key;

            th.setAttribute("aria-sort", selected
                ? this.sortDescending
                    ? "descending" : "ascending"
                : "none");

            const button = document.createElement("button");
            button.type = "button";
            button.textContent = label + (selected
                ? this.sortDescending ? " ▼" : " ▲"
                : "");

            button.addEventListener("click", () => {
                if (this.sortKey === key) {
                    this.sortDescending = !this.sortDescending;
                } else {
                    this.sortKey = key;
                    this.sortDescending = key !== "country";
                }

                this.renderTable();
            });

            th.appendChild(button);
            header.appendChild(th);
        }

        const body = document.createElement("tbody");

        for (const row of this.sortedRows()) {
            const tr = body.insertRow();

            if (!row.assigned) {
                tr.className = "country-unassigned";
            }

            for (const [key, label, digits] of this.columns) {
                const cell = tr.insertCell();
                const value = row[key];

                if (typeof value === "number") {
                    cell.textContent = this.format(value, digits ?? 0);
                } else {
                    cell.textContent = value ?? "–";
                }
            }
        }

        this.table.replaceChildren(head, body);
    }

    static aggregate(group, countryAt) {
        const entries = group?.locators ?? [];
        const countries = new Map();

        let totalReceptions = 0;
        let assignedReceptions = 0;
        let unassignedReceptions = 0;

        for (const entry of entries) {
            const count = entry.receptions;

            if (!Number.isSafeInteger(count) || count < 1) {
                throw new Error("Invalid locator reception count");
            }

            const result = countryAt(
                entry.latitude,
                entry.longitude,
                entry
            );

            if (result === "Wird geladen ..." ||
                result === "Nicht verfügbar") {
                throw new Error("Country index not ready");
            }

            const ambiguous = result.startsWith(
                "Grenzlage / Überlappung:"
            );

            const assigned = !ambiguous &&
                result !== "Ungültige Koordinaten" &&
                !result.startsWith("Nicht zuordenbar");

            const name = assigned
                ? result
                : ambiguous
                    ? "Grenzlage / Überlappung"
                    : "Nicht zuordenbar";

            const key = assigned ? "country:" + name
                : ambiguous ? "ambiguous" : "unknown";

            totalReceptions += count;

            if (assigned) {
                assignedReceptions += count;
            } else {
                unassignedReceptions += count;
            }

            if (!countries.has(key)) {
                countries.set(key, {
                    country: name,
                    assigned,
                    receptions: 0,
                    locators: new Set(),
                    snrSamples: 0,
                    snrSum: 0,
                    minSnr: null,
                    maxSnr: null,
                    distanceSum: 0,
                    distanceSamples: 0,
                    minDistance: null,
                    maxDistance: null,
                    firstSeen: null,
                    lastSeen: null
                });
            }

            const row = countries.get(key);

            row.receptions += count;
            row.locators.add(entry.locator);

            const samples = entry.snr_samples;

            if (!Number.isSafeInteger(samples) ||
                samples < 0 || samples > count) {
                throw new Error("Invalid SNR sample count");
            }

            if (samples > 0) {
                if (!Number.isFinite(entry.avg_snr_db)) {
                    throw new Error("Invalid average SNR");
                }

                row.snrSamples += samples;
                row.snrSum += entry.avg_snr_db * samples;

                if (Number.isFinite(entry.min_snr_db)) {
                    row.minSnr = row.minSnr === null
                        ? entry.min_snr_db
                        : Math.min(row.minSnr, entry.min_snr_db);
                }

                if (Number.isFinite(entry.max_snr_db)) {
                    row.maxSnr = row.maxSnr === null
                        ? entry.max_snr_db
                        : Math.max(row.maxSnr, entry.max_snr_db);
                }
            }

            const distance = entry.center_distance_km;

            if (Number.isFinite(distance) && distance >= 0) {
                row.distanceSum += distance * count;
                row.distanceSamples += count;

                row.minDistance = row.minDistance === null
                    ? distance
                    : Math.min(row.minDistance, distance);

                row.maxDistance = row.maxDistance === null
                    ? distance
                    : Math.max(row.maxDistance, distance);
            }

            const first = entry.first_seen_utc;
            const last = entry.last_seen_utc;

            if (first && (!row.firstSeen || first < row.firstSeen)) {
                row.firstSeen = first;
            }

            if (last && (!row.lastSeen || last > row.lastSeen)) {
                row.lastSeen = last;
            }
        }

        const rows = [...countries.values()].map(row => ({
            country: row.country,
            assigned: row.assigned,
            receptions: row.receptions,
            locator_count: row.locators.size,

            percentage: totalReceptions
                ? 100 * row.receptions / totalReceptions
                : 0,

            snr_samples: row.snrSamples,

            avg_snr_db: row.snrSamples
                ? row.snrSum / row.snrSamples
                : null,

            min_snr_db: row.minSnr,
            max_snr_db: row.maxSnr,

            avg_distance_km: row.distanceSamples
                ? row.distanceSum / row.distanceSamples
                : null,

            min_distance_km: row.minDistance,
            max_distance_km: row.maxDistance,

            first_seen_utc: row.firstSeen,
            last_seen_utc: row.lastSeen

        })).sort((a, b) =>
            Number(b.assigned) - Number(a.assigned) ||
            b.receptions - a.receptions ||
            a.country.localeCompare(b.country, "de")
        );

        return {
            country_count: rows.filter(r => r.assigned).length,
            total_receptions: totalReceptions,
            assigned_receptions: assignedReceptions,
            unassigned_receptions: unassignedReceptions,
            coverage_percentage: totalReceptions
                ? 100 * assignedReceptions / totalReceptions
                : 0,
            rows
        };
    }
}
