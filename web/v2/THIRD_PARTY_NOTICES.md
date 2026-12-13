# FT8 Analytics V2 - Third-Party Libraries

## Browser libraries

| Library | Version | License |
|---|---|---|
| MQTT.js | 5.16.1 | MIT |
| Apache ECharts | 6.1.0 | Apache-2.0 |
| Leaflet | 1.9.4 | BSD-2-Clause |

## Upstream repositories

- https://github.com/mqttjs/MQTT.js
- https://github.com/apache/echarts
- https://github.com/Leaflet/Leaflet

## Reproducible installation

Run `python3 web/v2/install_vendor.py`.

Package versions, download URLs, SHA512 archive integrity
and SHA256 file integrity are recorded in vendor.lock.json.

Original license and NOTICE files are extracted into lib/licenses/.
External libraries are excluded from Git and remain unmodified.

## Identified third-party components

- ZRender 6.1.0: BSD-3-Clause
- tslib 2.3.0: 0BSD
- D3 components: BSD-3-Clause
- Punycode 2.3.1: MIT
- ieee754: BSD-3-Clause
- safe-buffer: MIT
- regenerator-runtime: MIT
- @jspm/core: Apache-2.0
- @babel/runtime: MIT

Not all embedded component versions have been established.
A complete transitive license inventory must be reviewed before
redistributing the bundled libraries.

## Verification

- Original archive integrity: PASS
- Original MQTT.js byte equality: PASS
- Clean installation: PASS
- Idempotency: PASS
- Corrupted archive rejection: PASS
- Modified existing file protection: PASS

## Geographic map data

The dashboard uses geographic data derived from Natural Earth.

- https://www.naturalearthdata.com/
- https://www.naturalearthdata.com/about/terms-of-use/
- https://github.com/nvkelso/natural-earth-vector

License: Public domain.

The exact original upstream revisions were not retained.
The distributed derived files are identified by their SHA256
checksums below. Geographic attribution is approximate and
does not represent a political or legal determination.

### world.geojson

- Source dataset: Natural Earth Admin 0 Countries, 1:110m
- Features: 177
- SHA256: `0c1d32f4d32806f49ae4023498d62c88e1f61dcd8d19dbcdcf099bf5b8fc35f5`

### country-subunits.geojson

- Source dataset: Natural Earth Admin 0 Map Subunits, 1:10m
- Features: 360
- SHA256: `005d5506506c3fff9c6fefdc4411cc7328842c309589677d34d0c3249f12ee62`
