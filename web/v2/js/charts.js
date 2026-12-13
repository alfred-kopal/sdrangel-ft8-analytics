"use strict";

class DashboardCharts {
    constructor() {
        const style = getComputedStyle(document.documentElement);

        this.colors = {
            text: style.getPropertyValue("--text").trim(),
            muted: style.getPropertyValue("--muted").trim(),
            border: style.getPropertyValue("--border").trim(),
            accent: style.getPropertyValue("--accent").trim(),
            panel: style.getPropertyValue("--panel").trim()
        };

        this.distance = echarts.init(
            document.getElementById("distance-chart")
        );

        this.bearing = echarts.init(
            document.getElementById("bearing-chart")
        );

        this.snr = echarts.init(
            document.getElementById("snr-chart")
        );

        this.charts = [
            this.distance,
            this.bearing,
            this.snr
        ];

        this.resizeObserver = new ResizeObserver(() => {
            this.charts.forEach(chart => chart.resize());
        });

        this.charts.forEach(chart => {
            this.resizeObserver.observe(chart.getDom());
        });
    }

    baseOptions() {
        return {
            animationDuration: 400,
            animationDurationUpdate: 250,

            textStyle: {
                color: this.colors.text
            },

            tooltip: {
                backgroundColor: this.colors.panel,
                borderColor: this.colors.border,
                textStyle: {
                    color: this.colors.text
                },
                confine: true
            },

            grid: {
                left: 65,
                right: 25,
                top: 35,
                bottom: 65,
                containLabel: true
            }
        };
    }

    categoryAxis(labels) {
        return {
            type: "category",
            data: labels,
            axisLabel: {
                color: this.colors.muted,
                interval: 0,
                rotate: 30
            },
            axisLine: {
                lineStyle: {
                    color: this.colors.border
                }
            }
        };
    }

    valueAxis(name, integer = false) {
        return {
            type: "value",
            name,
            minInterval: integer ? 1 : undefined,
            axisLabel: {
                color: this.colors.muted
            },
            splitLine: {
                lineStyle: {
                    color: this.colors.border
                }
            }
        };
    }

    distanceLabels(bins) {
        return bins.map(bin =>
            `${bin.min_km.toLocaleString("de-DE")}–` +
            `${bin.max_km.toLocaleString("de-DE")}`
        );
    }

    renderDistance(bins) {
        this.distance.setOption({
            ...this.baseOptions(),

            tooltip: {
                ...this.baseOptions().tooltip,
                trigger: "axis"
            },

            xAxis: {
                ...this.categoryAxis(this.distanceLabels(bins)),
                name: "km",
                nameLocation: "middle",
                nameGap: 52
            },

            yAxis: this.valueAxis("Telegramme", true),

            series: [{
                name: "Telegramme",
                type: "bar",
                data: bins.map(bin => bin.receptions),
                itemStyle: {
                    color: this.colors.accent,
                    borderRadius: [4, 4, 0, 0]
                }
            }]
        }, true);
    }

    renderBearing(distribution) {
        const sectors = [
            "N", "NNE", "NE", "ENE",
            "E", "ESE", "SE", "SSE",
            "S", "SSW", "SW", "WSW",
            "W", "WNW", "NW", "NNW"
        ];

        const labels = [
            "N", "NNO", "NO", "ONO",
            "O", "OSO", "SO", "SSO",
            "S", "SSW", "SW", "WSW",
            "W", "WNW", "NW", "NNW"
        ];

        this.bearing.setOption({
            ...this.baseOptions(),

            tooltip: {
                ...this.baseOptions().tooltip,
                trigger: "item"
            },

            polar: {
                radius: "85%"
            },

            angleAxis: {
                type: "category",
                data: labels,
                startAngle: 101.25,
                clockwise: true,
                axisLabel: {
                    color: this.colors.text
                },
                axisTick: {
                    show: false
                }
            },

            radiusAxis: {
                type: "value",
                min: 0,
                minInterval: 1,
                axisLabel: {
                    color: this.colors.muted
                },
                splitLine: {
                    lineStyle: {
                        color: this.colors.border
                    }
                }
            },

            series: [{
                name: "Telegramme",
                type: "bar",
                coordinateSystem: "polar",
                data: sectors.map(sector =>
                    distribution.sectors?.find(entry => entry.direction === sector)?.receptions ?? 0
                ),
                itemStyle: {
                    color: this.colors.accent,
                    opacity: 0.85
                }
            }]
        }, true);
    }

    renderSnr(bins) {
        this.snr.setOption({
            ...this.baseOptions(),

            tooltip: {
                ...this.baseOptions().tooltip,
                trigger: "axis",
                valueFormatter: value =>
                    value == null
                        ? "Keine Messwerte"
                        : `${Number(value).toFixed(1)} dB`
            },

            xAxis: {
                ...this.categoryAxis(this.distanceLabels(bins)),
                name: "km",
                nameLocation: "middle",
                nameGap: 52
            },

            yAxis: {
                ...this.valueAxis("SNR [dB]"),
                scale: true
            },

            series: [{
                name: "Mittlerer SNR",
                type: "line",
                connectNulls: false,
                symbolSize: 8,
                data: bins.map(bin => ({
                    value: bin.avg_snr_db ?? null
                })),
                lineStyle: {
                    color: this.colors.accent,
                    width: 2
                },
                itemStyle: {
                    color: this.colors.accent
                }
            }]
        }, true);
    }

    update(group) {
        if (!group) {
            this.clear();
            return;
        }

        const bins = group.distance_distribution ?? [];

        this.renderDistance(bins);
        this.renderBearing(group.bearing_distribution ?? {});
        this.renderSnr(bins);
    }

    clear() {
        this.charts.forEach(chart => {
            chart.clear();
            chart.setOption({
                title: {
                    text: "Keine Empfangsdaten",
                    left: "center",
                    top: "middle",
                    textStyle: {
                        color: this.colors.muted,
                        fontSize: 13,
                        fontWeight: "normal"
                    }
                }
            });
        });
    }

    dispose() {
        this.resizeObserver.disconnect();
        this.charts.forEach(chart => chart.dispose());
    }
}
