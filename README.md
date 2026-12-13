# SDRangel FT8 Analytics

Open-source reception analytics for SDRangel, FT8 and FT4.

Transform decoded radio signals into persistent, geographically referenced reception statistics with SQLite, MQTT and Home Assistant. Designed for continuous operation, multiple physical receivers, long-term signal analysis and reproducible SDRangel builds.

![Live FT8 reception map](docs/screenshots/02-global-reception-map.webp)

*Actual reception data from a continuously operating 40 m receiving station. No simulated or synthetic demonstration data.*

## Real-world performance

24-hour reception snapshot, 13 December 2026:

| Metric | Result |
|---|---:|
| Received messages | 27,638 |
| Maidenhead locators | 420 |
| Countries | 47 |
| Average distance | 1,029 km |
| Maximum distance | 8,001 km |
| Average SNR | -15.1 dB |
| Geographic assignment rate | 92.3% |

## Key features

- Structured FT8 and FT4 raw telegram logging.
- Persistent, incremental SQLite data processing and preservation of original reception records.
- Collision-aware callsign hash resolution.
- Physical receiver identification by hardware type and serial number.
- Time-dependent receiver-to-antenna assignments.
- Support for multiple SDR receivers.
- Maidenhead locator geometry and great-circle paths.
- Geographic and DXCC statistics.
- Reception distance and bearing distributions, and signal quality analysis.
- MQTT publication with verified double-buffered snapshots.
- Home Assistant integration and MQTT entity discovery.
- Interactive web dashboard.
- Automated database backups and integrity verification.
- Reproducible, isolated SDRangel builds.

## SDRangel integration

![Dual receiver operation](docs/screenshots/01-sdrangel-dual-receiver.webp)

*Two SDRplay RSP1B receivers operating simultaneously with FT8, RTTY, WEFAX and satellite tracking configured.*

The current reference implementation uses **SDRangel 8.3.0 with the local patch series 001–012**. The pinned upstream commit is `86cd1c1fc0c411b4854d3a9f1ff23a469b1ffada`.

The patches extend SDRangel with structured reception logging, physical hardware identification, immutable decoder jobs, sample integrity improvements and SDRplay replay archive protection. All twelve patches are individually checksum-verified.

- [SDRangel 8.3.0 patches](patches/sdrangel-8.3.0/README.md)
- [Portable Build Manager](tools/sdrangel-build/README.md)
- [SDRangel upstream project](https://github.com/f4exb/sdrangel)

The earlier [SDRangel 8.2.0 patches](patches/sdrangel-8.2.0/README.md) remain available for historical compatibility.

## Geographic reception analysis

![Country statistics](docs/screenshots/03-country-statistics.webp)

Analyse reception counts, geographic coverage, signal quality, distance and first/last reception timestamps by country. The dashboard supports multiple observation periods, from one hour to the complete available reception history.

Geographic country assignment is based on Maidenhead locator positions. It is distinct from callsign-based DXCC identification. Geographic results are approximate, especially near national boundaries.

## Signal analysis and data integrity

![Signal analysis](docs/screenshots/04-signal-analysis.webp)

The dashboard combines reception statistics with operational monitoring of the MQTT snapshot transport. Distance distributions, reception bearings and SNR statistics support the evaluation of reception conditions.

Snapshot verification, connection status, data age and error counters provide visibility into the integrity of the data pipeline.

## Architecture

```mermaid
flowchart TD
    RX1[Physical SDR receiver 1] --> SDR[SDRangel]
    RX2[Physical SDR receiver 2] --> SDR
    SDR --> LOG[Structured FT8/FT4 JSONL logs]
    LOG --> IMP[Incremental importer]
    IMP --> DB[(SQLite schema 3)]
    DB --> DEC[Payload decoding]
    DEC --> DB
    DB --> GEO[Geographic aggregation]
    DB --> QA[Quality metrics]
    DB --> BAK[Verified backups]
    GEO --> PUB[MQTT snapshot publisher]
    QA --> PUB
    PUB --> BROKER[MQTT broker]
    BROKER --> HA[Home Assistant]
    BROKER --> WEB[Interactive web dashboard]
```

Physical receiver identity is propagated through the SDRplay reception and decoding pipeline. Schema-3 receiver assignment uses the recorded hardware identity rather than mutable SDRangel DeviceSet indices. Unidentified sources remain unassigned. Historical schema-2 records can be assigned using explicitly bounded channel mappings and verified source filenames.

## Requirements

### Tested reference environment

| Component | Version / Specification |
|---|---|
| Operating system | openSUSE Tumbleweed |
| Architecture | Linux x86_64 |
| SDRangel | 8.3.0 – Local Patch Series 001–012 |
| SDRplay API | 3.15.2 |
| SDR hardware | 2 × SDRplay RSP1B |
| FT8/FT4 decoder | Integrated libft8 |
| Database schema | 3 |
| Build Manager | 2.0.1 |
| GUI framework | Qt5 |
| CPU | Intel Core i9-13900KS |
| RAM | 64 GiB |
| Python | 3.13.18 |
| SQLite | 3.54.1 |

The reference hardware describes the tested installation, not the minimum hardware requirements.

### Software requirements

- Python 3.11 or newer, with SQLite support.
- SDRangel with compatible reception logging (structured JSONL for V2).
- Mosquitto command-line clients and MQTT broker for MQTT integration.
- CTY country data for DXCC resolution.
- systemd user services for optional automated operation.
- Web browser for the V2 dashboard.
- Home Assistant for the documented integration.

The Python analytics components do not require external Python packages. Compatibility with every Python version and Linux distribution has not yet been independently tested.

## Getting started

1. Clone this repository.
2. Install the required software dependencies.
3. Build or install a compatible SDRangel version using the [patch documentation](patches/sdrangel-8.3.0/README.md) and [Build Manager](tools/sdrangel-build/README.md).
4. Configure the local analytics installation.
5. Initialize a new V2 database or migrate an existing schema-2 database.
6. Configure physical receivers and antennas.
7. Adapt and enable the required processing, backup and publication services in `systemd/`.
8. Install the dashboard browser libraries using `web/v2/install_vendor.py` and adapt the deployment to the target environment.

Configuration examples:

- [General configuration](config.example.toml)
- [Hardware configuration](hardware.example.toml)

Installation-specific settings belong in `config.local.toml`. Hardware example settings are not loaded automatically. Replace the example receiver serial numbers, station identifiers, antenna identifiers and coordinates with the actual installation values. The station identifier must match the importer's station ID.

### Existing installations

Existing V2 schema-2 databases must be migrated to schema 3 using `ft8_v2_migrate.py` before starting the updated services.

Stop acquisition, prevent scheduled V2 import, processing, publishing and backup jobs from running, and complete pending imports in a controlled manner. Create and verify a database backup before migration. Preserve the previous software, configuration and raw log files.

The migration preserves historical telegrams and their existing hardware assignments. Do not overwrite a schema-3 database with an old schema-2 backup without preserving all newly received data and raw log files.

## Validation

The original reference installation passed:

- Complete Linux Release build with 141 GUI and 136 server plugins.
- Independent reconstruction of the twelve-patch source tree.
- 55 synthetic Core, FT8 and FT4 runtime tests.
- Database migration and incremental import regression tests.
- Dual SDRplay RSP1B production operation.
- Live schema-3 JSONL import and physical hardware assignment for the HF receiver.

The portable Build Manager profile registration and patch application have also been verified. A complete build through the portable manager and validation on additional Linux distributions remain outstanding.

Known limitations include physical replay transitions under load and live channel migration. Replay archive protection currently targets SDRplay sources. Geographic results are based on locator-derived positions, not exact transmitter coordinates.

## Documentation

| Document | Description |
|---|---|
| [SDRangel patches](patches/sdrangel-8.3.0/README.md) | Upstream revision and patch series |
| [Build Manager](tools/sdrangel-build/README.md) | Reproducible Linux builds |
| [Configuration example](config.example.toml) | General configuration |
| [Hardware example](hardware.example.toml) | Receiver and antenna configuration |
| [Third-party notices](web/v2/THIRD_PARTY_NOTICES.md) | Browser libraries and geographic data |
| [Source documentation](docs/SOURCE_CODE.md) | Original technical source documentation (V1) |
| [Legacy V1 documentation](docs/legacy/V1.md) | Original text-log analytics |

## Roadmap

- Internationalization: selectable English and German dashboard.
- Optional satellite AOS preset reload and Doppler-only operation.
- Further physical replay and live channel migration validation.
- Receiver and antenna performance comparisons.
- Additional Linux distribution validation.
- Upstream contribution of independently reproducible SDRangel fixes.

## Project status

Active development, tested in a continuously operating reception environment. The SDRangel modifications are unofficial and are not an upstream SDRangel release.

Contributions, reproducible bug reports and technical feedback are welcome.

## Privacy

Reception logs may include callsigns, timestamps, hardware identifiers and local paths. Never commit credentials, private configuration, production databases or personal reception logs. The example screenshots show real reception data and an approximate receiving location with the author's consent.

## Author

Alfred Kopal

## License

The independent analytics software is licensed under the [MIT License](LICENSE).

SDRangel source modifications retain the applicable upstream GPL license and copyright notices. Geographic reference data is derived from Natural Earth and is public domain. Additional third-party components retain their respective licenses.
