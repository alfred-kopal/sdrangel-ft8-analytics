"use strict";

class DashboardMap {
    constructor(onCountryStateChange = null) {
        this.onCountryStateChange = onCountryStateChange;
        this.map = L.map("reception-map", {
            preferCanvas: true,
            minZoom: 1,
            maxZoom: 12,
            worldCopyJump: true
        }).setView([20, 0], 2);

        this.background = L.layerGroup().addTo(this.map);
        this.paths = L.featureGroup().addTo(this.map);
        this.locators = L.featureGroup().addTo(this.map);
        this.station = L.featureGroup().addTo(this.map);

        this.status = document.getElementById("map-status");

        this.groupKey = null;
        this.baseLoaded = false;
        this.countryIndex = [];
        this.countryState = "loading";
        this.countryCache = new Map();
        this.countryCacheLimit = 20000;

        this.resizeObserver = new ResizeObserver(() => {
            this.map.invalidateSize();
        });

        this.resizeObserver.observe(this.map.getContainer());

        this.loadBackground();
        this.loadCountries();
    }

    async loadBackground() {
        try {
            const response = await fetch("data/world.geojson?v=0.1.4");

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const geojson = await response.json();


            L.geoJSON(geojson, {
                interactive: false,
                style: {
                    color: "#81909d",
                    weight: 0.7,
                    fillColor: "#8295a3",
                    fillOpacity: 0.18
                }
            }).addTo(this.background);

            this.background.eachLayer(layer => {
                if (layer.bringToBack) {
                    layer.bringToBack();
                }
            });

            this.baseLoaded = true;

        } catch (error) {
            console.warn("Local map background:", error.message);
            this.baseLoaded = false;
        }
    }

    async loadCountries() {
        this.countryState = "loading";
        this.countryCache.clear();

        try {
            const response = await fetch(
                "data/country-subunits.geojson?v=0.1.7"
            );

            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }

            const geojson = await response.json();

            this.buildCountryIndex(geojson);

            if (!this.countryIndex.length) {
                throw new Error("Empty country index");
            }

            this.countryState = "ready";

        } catch (error) {
            this.countryState = "error";
            this.countryIndex = [];
            console.warn("Country geometries:", error.message);

        } finally {
            this.refreshCountryPopups();
            this.onCountryStateChange?.();
        }
    }

    buildCountryIndex(geojson) {
        this.countryIndex = [];

        for (const feature of geojson.features ?? []) {
            const geometry = feature.geometry;
            const properties = feature.properties ?? {};
            const name = properties.NAME_DE ||
                properties.NAME || properties.ADMIN;

            if (!geometry || !name) continue;

            const polygons = geometry.type === "Polygon"
                ? [geometry.coordinates]
                : geometry.type === "MultiPolygon"
                    ? geometry.coordinates : [];

            for (const rings of polygons) {
                if (!rings.length || !rings[0].length) continue;

                let west = Infinity, east = -Infinity;
                let south = Infinity, north = -Infinity;

                for (const [lon, lat] of rings[0]) {
                    west = Math.min(west, lon);
                    east = Math.max(east, lon);
                    south = Math.min(south, lat);
                    north = Math.max(north, lat);
                }

                this.countryIndex.push({
                    name,
                    region: properties.REGION_DE || null,
                    regionCode: properties.SU_A3 || null,
                    rings, west, east, south, north
                });
            }
        }
    }

    pointInRing(lon, lat, ring) {
        let inside = false;
        const eps = 1e-9;

        for (let i = 0, j = ring.length - 1;
             i < ring.length; j = i++) {

            const [xi, yi] = ring[i];
            const [xj, yj] = ring[j];

            const dx = xj - xi;
            const dy = yj - yi;
            const length = Math.hypot(dx, dy);

            if (length <= eps) continue;

            const cross = (lon - xi) * dy -
                          (lat - yi) * dx;

            if (Math.abs(cross) <= eps * length &&
                lon >= Math.min(xi, xj) - eps &&
                lon <= Math.max(xi, xj) + eps &&
                lat >= Math.min(yi, yj) - eps &&
                lat <= Math.max(yi, yj) + eps) {
                return 2;
            }

            if ((yi > lat) !== (yj > lat) &&
                lon < dx * (lat - yi) / dy + xi) {
                inside = !inside;
            }
        }

        return inside ? 1 : 0;
    }

    clipRingArea(ring, bounds) {
        const {west, south, east, north} = bounds;

        let points = ring;

        const edges = [
            [0, west, 1],
            [0, east, -1],
            [1, south, 1],
            [1, north, -1]
        ];

        for (const [axis, boundary, direction] of edges) {
            if (points.length < 3) return 0;

            const output = [];

            const inside = point =>
                direction * (point[axis] - boundary) >= 0;

            const intersection = (a, b) => {
                const t = (boundary - a[axis]) /
                    (b[axis] - a[axis]);

                const result = [
                    a[0] + t * (b[0] - a[0]),
                    a[1] + t * (b[1] - a[1])
                ];

                result[axis] = boundary;

                return result;
            };

            let previous = points[points.length - 1];
            let previousInside = inside(previous);

            for (const current of points) {
                const currentInside = inside(current);

                if (currentInside !== previousInside) {
                    output.push(
                        intersection(previous, current)
                    );
                }

                if (currentInside) {
                    output.push(current);
                }

                previous = current;
                previousInside = currentInside;
            }

            points = output;
        }

        if (points.length < 3) return 0;

        let area = 0;

        // Lokaler Koordinatenursprung zur Verbesserung
        // der numerischen Stabilitaet.

        for (let i = 0; i < points.length; i++) {
            const a = points[i];
            const b = points[(i + 1) % points.length];

            area +=
                (a[0] - west) * (b[1] - south) -
                (b[0] - west) * (a[1] - south);
        }

        return Math.abs(area) / 2;
    }

    polygonOverlapArea(polygon, bounds) {
        const outerArea = this.clipRingArea(
            polygon.rings[0], bounds
        );

        if (outerArea === 0) return 0;

        const holeArea = polygon.rings
            .slice(1)
            .reduce((sum, ring) =>
                sum + this.clipRingArea(ring, bounds), 0
            );

        return Math.max(0, outerArea - holeArea);
    }

    countryIntersections(bounds) {
        const {west, south, east, north} = bounds;

        if (![west, south, east, north]
                .every(Number.isFinite) ||
            west < -180 || east > 180 ||
            south < -90 || north > 90 ||
            west >= east || south >= north) {
            throw new Error("Invalid locator bounds");
        }

        const matches = new Map();

        const epsilon = 1e-12;

        for (const polygon of this.countryIndex) {
            if (polygon.east <= west ||
                polygon.west >= east ||
                polygon.north <= south ||
                polygon.south >= north) {
                continue;
            }

            const area = this.polygonOverlapArea(
                polygon, bounds
            );

            if (area > epsilon) {
                if (!matches.has(polygon.name)) {
                    matches.set(polygon.name, {
                        area: 0,
                        regions: new Set()
                    });
                }

                const match = matches.get(polygon.name);
                match.area += area;
                match.regions.add(polygon.region ?? null);
            }
        }

        return [...matches.entries()]
            .map(([country, match]) => ({
                country,
                area_deg2: match.area,
                regions: [...match.regions]
            }))
            .sort((a, b) =>
                b.area_deg2 - a.area_deg2 ||
                a.country.localeCompare(b.country, "de")
            );
    }

    countryAt(lat, lon, includeRegions = false) {
        const finish = (country, regions = []) =>
            includeRegions
                ? {country, regions}
                : country;

        if (this.countryState === "loading") {
            return finish("Wird geladen ...");
        }

        if (this.countryState !== "ready") {
            return finish("Nicht verfügbar");
        }

        if (!Number.isFinite(lat) ||
            !Number.isFinite(lon) ||
            Math.abs(lat) > 90) {
            return finish("Ungültige Koordinaten");
        }

        lon = ((lon + 180) % 360 + 360) % 360 - 180;

        const matches = new Map();

        for (const p of this.countryIndex) {
            for (const x of [lon, lon - 360, lon + 360]) {
                if (x < p.west - 1e-9 ||
                    x > p.east + 1e-9 ||
                    lat < p.south - 1e-9 ||
                    lat > p.north + 1e-9) continue;

                if (!this.pointInRing(x, lat, p.rings[0])) {
                    continue;
                }

                const inHole = p.rings.slice(1).some(
                    ring => this.pointInRing(x, lat, ring) === 1
                );

                if (!inHole) {
                    if (!matches.has(p.name)) {
                        matches.set(p.name, new Set());
                    }

                    matches.get(p.name).add(p.region ?? null);
                }
            }
        }

        if (matches.size > 1) {
            return finish(
                "Grenzlage / Überlappung: " +
                [...matches.keys()].sort().join(" / ")
            );
        }

        if (matches.size === 1) {
            const [country, regions] =
                matches.entries().next().value;

            return finish(country, [...regions]);
        }

        return finish(
            "Nicht zuordenbar (Meer / Kartengrenze)"
        );
    }

    formatCountryRegions(regions = []) {
        const unique = [...new Set(regions)];

        if (unique.length === 0) return null;

        if (unique.length === 1) {
            return unique[0] ?? null;
        }

        const labels = unique
            .map(region =>
                region ?? "Gebiet ohne separate Bezeichnung"
            )
            .sort((a, b) => a.localeCompare(b, "de"));

        return "Mehrdeutig: " + labels.join(" / ");
    }

    resolveLocatorCountry(entry) {
        if (this.countryState === "loading") {
            return {
                country: "Wird geladen ...",
                method: "–"
            };
        }

        if (this.countryState !== "ready") {
            return {
                country: "Nicht verfügbar",
                method: "–"
            };
        }

        const key = JSON.stringify([
            entry.locator,
            entry.latitude,
            entry.longitude,
            entry.west,
            entry.south,
            entry.east,
            entry.north
        ]);

        if (this.countryCache.has(key)) {
            return this.countryCache.get(key);
        }

        const centerResult = this.countryAt(
            entry.latitude,
            entry.longitude,
            true
        );

        const center = centerResult.country;

        let result = {
            country: center,
            region: this.formatCountryRegions(
                centerResult.regions
            ),
            method: "Mittelpunkt"
        };

        if (center === "Ungültige Koordinaten") {
            result.method = "Ungültige Geometrie";

        } else if (center.startsWith("Nicht zuordenbar")) {
            const bounds = {
                west: entry.west,
                south: entry.south,
                east: entry.east,
                north: entry.north
            };

            try {
                const matches = this.countryIntersections(bounds);

                if (matches.length === 1) {
                    result = {
                        country: matches[0].country,
                        region: this.formatCountryRegions(
                            matches[0].regions
                        ),
                        method: "Flächenüberschneidung"
                    };

                } else if (matches.length > 1) {
                    result = {
                        country: "Grenzlage / Überlappung: " +
                            matches.map(m => m.country)
                                .sort()
                                .join(" / "),
                        method: "Mehrdeutige Flächenüberschneidung"
                    };

                } else {
                    result = {
                        country: "Nicht zuordenbar (Meer / Kartengrenze)",
                        method: "Kein Flächentreffer"
                    };
                }

            } catch (error) {
                result = {
                    country: "Nicht zuordenbar (ungültige Locator-Grenzen)",
                    method: "Ungültige Geometrie"
                };
            }
        }

        if (this.countryCache.size >= this.countryCacheLimit) {
            const oldest = this.countryCache.keys().next().value;
            this.countryCache.delete(oldest);
        }

        this.countryCache.set(key, result);

        return result;
    }

    refreshCountryPopups() {
        this.locators.eachLayer(layer => {
            if (layer.isPopupOpen()) {
                layer.getPopup().update();
            }
        });
    }

    format(value, digits = 0) {
        if (value == null || !Number.isFinite(value)) {
            return "–";
        }

        return value.toLocaleString("de-DE", {
            minimumFractionDigits: digits,
            maximumFractionDigits: digits
        });
    }

    color(count, maximum) {
        const ratio = Math.log1p(count) /
            Math.log1p(Math.max(1, maximum));

        const hue = 220 * (1 - ratio);

        return `hsl(${hue}, 85%, 48%)`;
    }

    greatCircle(start, end) {
        const rad = Math.PI / 180;
        const deg = 180 / Math.PI;

        const vector = ([lat, lon]) => [
            Math.cos(lat * rad) * Math.cos(lon * rad),
            Math.cos(lat * rad) * Math.sin(lon * rad),
            Math.sin(lat * rad)
        ];

        const a = vector(start);
        const b = vector(end);

        const dot = Math.max(-1, Math.min(1,
            a.reduce((sum, v, i) => sum + v * b[i], 0)
        ));

        const angle = Math.acos(dot);
        const denominator = Math.sin(angle);

        if (Math.abs(denominator) < 1e-10) {
            return [start, end];
        }

        const steps = Math.max(12, Math.ceil(angle * deg / 2));
        const points = [];
        let previousLon = start[1];

        for (let i = 0; i <= steps; i++) {
            const t = i / steps;
            const wa = Math.sin((1 - t) * angle) / denominator;
            const wb = Math.sin(t * angle) / denominator;

            const [x, y, z] = a.map(
                (v, j) => wa * v + wb * b[j]
            );

            const lat = Math.atan2(z, Math.hypot(x, y)) * deg;
            let lon = Math.atan2(y, x) * deg;

            while (lon - previousLon > 180) lon -= 360;
            while (lon - previousLon < -180) lon += 360;

            points.push([lat, lon]);
            previousLon = lon;
        }

        return points;
    }

    popup(locator) {
        const element = document.createElement("div");

        const title = document.createElement("strong");
        title.textContent = `Maidenhead ${locator.locator}`;
        element.appendChild(title);

        const geography = this.resolveLocatorCountry(locator);

        const rows = [
            ["Land (geografisch)", geography.country],
            ["Teilgebiet", geography.region ?? "–"],
            ["Zuordnungsmethode", geography.method],
            ["Telegramme", this.format(locator.receptions)],
            ["Direkt identifizierte Stationen",
                this.format(locator.directly_identified_stations)],
            ["Locator-Präzision",
                `${locator.precision} Stellen`],
            ["Entfernung zum Mittelpunkt",
                `${this.format(locator.center_distance_km)} km`],
            ["Entfernungsbereich",
                `${this.format(locator.min_distance_km)} bis ` +
                `${this.format(locator.max_distance_km)} km`],
            ["Azimut",
                `${this.format(locator.bearing_deg, 1)}°`],
            ["Mittlerer SNR",
                `${this.format(locator.avg_snr_db, 1)} dB`],
            ["Minimaler SNR",
                `${this.format(locator.min_snr_db, 1)} dB`],
            ["Maximaler SNR",
                `${this.format(locator.max_snr_db, 1)} dB`],
            ["Erster Empfang UTC", locator.first_seen_utc],
            ["Letzter Empfang UTC", locator.last_seen_utc]
        ];

        const table = document.createElement("table");

        for (const [label, value] of rows) {
            const row = table.insertRow();

            row.insertCell().textContent = label;
            row.insertCell().textContent = value ?? "–";
        }

        element.appendChild(table);

        return element;
    }

    update(group) {
        if (!group) {
            this.clear();
            return;
        }

        const key = JSON.stringify([
            group.receiver_id,
            group.antenna_id,
            group.mode,
            group.base_frequency_hz,
            group.receiver_latitude,
            group.receiver_longitude
        ]);

        const changed = key !== this.groupKey;

        const entries = group.locators ?? [];

        const maximum = entries.reduce(
            (max, entry) => Math.max(max, entry.receptions),
            1
        );

        this.paths.clearLayers();
        this.locators.clearLayers();
        this.station.clearLayers();

        const position = [
            group.receiver_latitude,
            group.receiver_longitude
        ];

        if (position.every(Number.isFinite)) {
            const marker = L.circleMarker(position, {
                radius: 8,
                color: "#ffffff",
                weight: 2,
                fillColor: "#00a86b",
                fillOpacity: 1
            });

            const label = document.createElement("div");
            label.textContent =
                `Empfangsstandort: ${group.receiver_id}`;

            marker.bindPopup(label);
            marker.addTo(this.station);
        }

        for (const entry of entries) {
            const bounds = [
                [entry.south, entry.west],
                [entry.north, entry.east]
            ];

            if (!bounds.flat().every(Number.isFinite)) {
                continue;
            }

            const center = [
                entry.latitude,
                entry.longitude
            ];

            if (!center.every(Number.isFinite)) {
                continue;
            }

            const color = this.color(entry.receptions, maximum);

            if (position.every(Number.isFinite)) {
                L.polyline(this.greatCircle(position, center), {
                    color,
                    weight: 1.4 + 2.1 * (
                        Math.log(Math.max(1, entry.receptions)) /
                        Math.log(Math.max(2, maximum))
                    ),
                    opacity: 0.35,
                    interactive: false,
                    smoothFactor: 0.5
                }).addTo(this.paths);
            }

            const rectangle = L.circleMarker(center, {
                radius: 6,
                color,
                weight: 1,
                fillColor: color,
                fillOpacity: 0.85
            });

            rectangle.bindPopup(() => this.popup(entry));

            rectangle.bindTooltip(
                `${entry.locator}: ${entry.receptions} Telegramme`
            );

            rectangle.addTo(this.locators);
        }

        this.locators.eachLayer(layer => layer.bringToFront());
        this.station.eachLayer(layer => layer.bringToFront());

        if (changed) {
            const bounds = L.latLngBounds([]);

            if (this.locators.getBounds().isValid()) {
                bounds.extend(this.locators.getBounds());
            }

            if (this.station.getBounds().isValid()) {
                bounds.extend(this.station.getBounds());
            }

            if (bounds.isValid()) {
                this.map.fitBounds(bounds, {
                    padding: [30, 30],
                    maxZoom: 7,
                    animate: false
                });
            }
        }

        this.groupKey = key;

        this.status.textContent =
            `${this.format(entries.length)} Locator | ` +
            `Empfangshäufigkeit: Blau/dünn = niedrig, Rot/dick = hoch | ` +
            `Maximum: ${this.format(maximum)} Telegramme`;
    }

    clear() {
        this.paths.clearLayers();
        this.locators.clearLayers();
        this.station.clearLayers();
        this.groupKey = null;
        this.status.textContent = "Keine Kartendaten";
    }

    dispose() {
        this.resizeObserver.disconnect();
        this.map.remove();
    }
}
