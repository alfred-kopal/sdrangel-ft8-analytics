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

The current Kubuntu reference build uses **SDRangel 8.3.0 with the local patch series 001–014**. The original openSUSE reference profile with patches 001–012 remains available. The pinned upstream commit is `86cd1c1fc0c411b4854d3a9f1ff23a469b1ffada`.

The patches extend SDRangel with structured reception logging, physical hardware identification, immutable decoder jobs, sample integrity improvements and SDRplay replay archive protection. All fourteen patches are individually checksum-verified. Patches 013 and 014 address OpenGL ES shader precision compatibility and automatic APT decoder dependency detection.

- [SDRangel 8.3.0 patches](patches/sdrangel-8.3.0/README.md)
- [Build Manager 2.1.1](tools/sdrangel-build/README.md)
- [Dependency Manager 1.0.0](tools/sdrangel-build/dependencies/README.md)
- [Kubuntu dependency manifest](tools/sdrangel-build/dependencies/manifest-kubuntu.json)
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
    IMP --> DB[(SQLite schema 4)]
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

### Current SDRangel reference environment

| Component | Version / Specification |
|---|---|
| Operating system | Kubuntu 26.04.1 LTS |
| Architecture | Linux x86_64 |
| Desktop | KDE Plasma 6.6.7 / Wayland |
| SDRangel | 8.3.0 – Local Patch Series 001–014 |
| Reference profile | `8.3.0-kubuntu-014` |
| SDRplay API | 3.15 series |
| SDR hardware | 2 × SDRplay RSP1B |
| GUI framework | Qt 6.10.2 |
| Compiler | GCC 15.2.0 |
| Build system | CMake 4.2.3 / Ninja 1.13.2 |
| Build Manager | 2.1.1 |
| Dependency Manager | 1.0.0 |
| GUI plugins | 125 |
| Server plugins | 120 |
| CPU | Intel Core i9-13900KS |
| RAM | 64 GiB |

### Migration from openSUSE to Kubuntu

The SDRangel reference workstation was migrated from openSUSE
Tumbleweed to Kubuntu 26.04.1 LTS in December 2026.

The migration followed difficulties maintaining the Map and
Qt WebEngine functionality after system updates. During the
investigation, incompatible ICU library requirements were
encountered when attempting to restore the Qt5 environment.

The migration provided an opportunity to establish a Qt6-based
reference build on a long-term support distribution and to
automate the preparation of external source dependencies.

The original openSUSE profile remains available for compatibility
and historical comparison.

| Build characteristic | openSUSE | Kubuntu |
|---|---:|---:|
| Application patches | 12 | 14 |
| GUI plugins | 141 | 125 |
| Server plugins | 136 | 120 |
| Total plugins | 277 | 245 |
| Common plugin entries | 233 | 233 |
| Profile-specific entries | 44 | 12 |

The Kubuntu reference build adds APT decoding, Inmarsat-C
decoding, Morse decoding, Star Tracker and SigMF recording and
playback support compared with the original reference inventory.

The openSUSE profile includes additional hardware-specific
plugins. A summary and links to both complete plugin
inventories are available in the
[Build Manager documentation](tools/sdrangel-build/README.md).

The SDRangel application and analytics services have been
successfully migrated to the Kubuntu reference workstation.
End-to-end reception, database processing, MQTT publication
and Home Assistant integration were validated on 23 December 2026.

### Original openSUSE reference environment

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
3. Build or install a compatible SDRangel version. For the Kubuntu reference build, prepare the external libraries using the [Dependency Manager](tools/sdrangel-build/dependencies/README.md), then follow the [Build Manager](tools/sdrangel-build/README.md) instructions. See the [patch documentation](patches/sdrangel-8.3.0/README.md) for the application modifications.
4. Configure the local analytics installation.
5. Initialize a schema-4 database or migrate an existing V2 database.
6. Configure physical receivers and antennas.
7. Configure the unified processing pipeline, MQTT scheduler and optional backup timer in `systemd/`.
8. Install the dashboard browser libraries using `web/v2/install_vendor.py` and adapt the deployment to the target environment.

Configuration examples:

- [General configuration](config.example.toml)
- [Hardware configuration](hardware.example.toml)

Installation-specific settings belong in `config.local.toml`. Hardware example settings are not loaded automatically. Replace the example receiver serial numbers, station identifiers, antenna identifiers and coordinates with the actual installation values. The station identifier must match the importer's station ID.

### Existing installations

Existing V2 databases must be migrated to schema 4 before starting
the updated services. The migration module `ft8_v2_migrate.py`
provides transactional migrations from schema 2 to schema 3
and from schema 3 to schema 4.

Stop acquisition, prevent scheduled V2 import, processing, publishing and backup jobs from running, and complete pending imports in a controlled manner. Create and verify a database backup before migration. Preserve the previous software, configuration and raw log files.

The migration preserves existing native telegrams and their hardware
assignments. Never restore an older database without preserving all
subsequently received data and raw log files.

### Unified V1/V2 database

Database schema 4 supports both historical text telegrams and
native binary telegrams in the same `raw_telegrams` table.

| Record schema | Original data |
|---|---|
| 1 | Original V1 text bytes in `raw_text` |
| 2 | Native binary telegram with historical hardware mapping |
| 3 | Native binary telegram with recorded hardware identity |

The database schema version is independent of the record schema
version. Native SDRangel JSONL logging remains at schema 3.

Historical records use the `legacy-v1` decoder identifier.
Unavailable raw bits and CRC values remain NULL rather than
being reconstructed or fabricated.

Historical hardware assignments require independent confirmation.
Native decoder and CRC quality statistics exclude legacy records.

The reference consolidation imported V1 records preceding the
V2 reception period and filled reception slots absent from V2.
Existing native reception periods took precedence.

The consolidation was performed as a controlled reference migration;
it is not an automatic conversion of arbitrary V1 databases.

The V1 database was retired from production after successful
validation. Its verified archival backup was retained.

### Automated operation

The recommended systemd configuration consists of:

- `ft8-v2-pipeline.timer`: incremental processing every minute.
- `ft8-v2-pipeline.service`: sequential import and payload decoding.
- `20-mqtt.conf`: consolidated reception statistics.
- `30-dxcc.conf`: consolidated DXCC statistics.
- `ft8-v2-publish.service`: independent V2 MQTT snapshot scheduler.
- `ft8-v2-backup.timer`: weekly verified database backup.

Install the pipeline service together with its drop-in directory.
Do not enable the legacy V1 importer or the separate V2 import
and processing timers alongside the unified pipeline.

V1-compatible MQTT topics and Home Assistant entity identifiers
remain unchanged. Both dashboard generations use the consolidated
database.

The reference backup policy retains two verified weekly backups.
Integrity and SHA256 verification are enabled.

## Validation

### Original openSUSE reference installation

The original reference installation passed:

- Complete Linux Release build with 141 GUI and 136 server plugins.
- Independent reconstruction of the twelve-patch source tree.
- 55 synthetic Core, FT8 and FT4 runtime tests.
- Database migration and incremental import regression tests.
- Dual SDRplay RSP1B production operation.
- Live schema-3 JSONL import and physical hardware assignment for the HF receiver.

### Kubuntu build reproduction

A complete isolated build reproduction was performed on
22 December 2026 using the Kubuntu reference environment.

| Verification | Result |
|---|---|
| External source dependency builds | 9/9 |
| Pinned dependency submodules | 3/3 |
| External compatibility patches | 2/2 |
| SDRangel application patches | 14/14 |
| Reconstructed CMake options | 153/153 |
| Compilation errors | 0 |
| Additional compiler warnings compared with production | 0 |
| GUI plugin inventory | 125/125 |
| Server plugin inventory | 120/120 |
| Dynamic dependency checks | 247/247 |
| Isolated Qt plugin instantiation | 245/245 |
| Unexpected project library paths | 0 |
| Static MBEVocoder link checks | 4/4 |
| Installation recovery without recompilation | Passed |

All nine external source dependencies were rebuilt using
the pinned dependency manifest.

The resulting SDRangel installation was verified independently
of the production installation. Both application executables
and all 245 plugins passed dynamic dependency checks without
an externally supplied library search path.

Each plugin was also loaded and instantiated in a separate
Qt process.

### Kubuntu production validation

The operational installation was verified with two physical
SDRplay RSP1B receivers.

- Correct physical receiver assignment.
- Simultaneous operation of both receivers.
- FT8 reception and schema-3 JSONL recording.
- Recorded physical receiver identity and UTC timestamps.
- Satellite Tracker and Map availability.
- Separate local Web API and MCP server ports.
- Successful loading of the GUI plugin inventory.

### Schema-4 consolidation validation

Reference migration completed on 23 December 2026.

| Verification | Result |
|---|---:|
| Historical V1 records imported | 578,050 |
| Reception-gap records included | 2,872 |
| Original native V2 records retained | 655,234 |
| Additional native records imported before deployment | 10,212 |
| Consolidated raw records at deployment | 1,243,496 |
| Accepted and processed records | 1,067,984 |
| Duplicate records retained | 175,512 |
| Pending decoding at deployment | 0 |
| Foreign key and SQLite integrity checks | Passed |
| Repeated import and decoding tests | Passed |
| Production WAL and concurrent access | Passed |
| Automated MQTT and DXCC publication | Passed |
| Operation without the V1 database | Passed |

All five geographic observation periods were validated
against independent SQL queries. Both 40 m and 160 m
reception groups were verified.

The weekly backup timer was installed and scheduled.
Its first scheduled execution remains to be verified.

### Validation limits

The isolated reproduction was performed on the reference host.
Independent installation on a freshly provisioned system and
functional testing of every individual plugin remain outstanding.

The compiler warning inventory matched the production build.
Individual warnings remain subject to further investigation.

Source and build reconstruction have been validated.
Bit-for-bit binary reproducibility across different installation
prefixes has not been established.

Known limitations include physical replay transitions under load and live channel migration. Replay archive protection currently targets SDRplay sources. Geographic results are based on locator-derived positions, not exact transmitter coordinates.

## Documentation

| Document | Description |
|---|---|
| [SDRangel patches](patches/sdrangel-8.3.0/README.md) | Upstream revision and patch series |
| [Build Manager](tools/sdrangel-build/README.md) | Isolated Linux builds and reference profiles |
| [Dependency Manager](tools/sdrangel-build/dependencies/README.md) | Automated source dependency preparation and verification |
| [Dependency manifest](tools/sdrangel-build/dependencies/manifest-kubuntu.json) | Pinned Kubuntu dependency revisions and build options |
| [Kubuntu reference profile](tools/sdrangel-build/reference-profile-kubuntu.json) | SDRangel build configuration and patch checksums |
| [Kubuntu plugin inventory](tools/sdrangel-build/reference-plugins-kubuntu.json) | Verified GUI and server plugin inventory |
| [Configuration example](config.example.toml) | General configuration |
| [Hardware example](hardware.example.toml) | Receiver and antenna configuration |
| [Third-party notices](web/v2/THIRD_PARTY_NOTICES.md) | Browser libraries and geographic data |
| [Python module reference](docs/MODULE_REFERENCE.md) | Automatically generated module index, interfaces and internal dependencies |
| [Documentation generator](tools/generate_module_reference.py) | Generate and verify the Python module reference |
| [Historical source documentation](docs/SOURCE_CODE.md) | Original technical source documentation (V1) |
| [Legacy V1 documentation](docs/legacy/V1.md) | Original text-log analytics |

## Maintaining the Python module reference

The [Python module reference](docs/MODULE_REFERENCE.md) is
generated directly from the tracked Python source files using
the Python abstract syntax tree.

It includes the module descriptions, function signatures,
classes, methods, nested functions and statically identifiable
internal imports.

Generate an updated reference from the repository root.

    python3 tools/generate_module_reference.py

Verify that the existing reference matches the current source
tree without modifying the document.

    python3 tools/generate_module_reference.py --check

The verification command returns a non-zero exit status if
the reference is missing or outdated.

The generator uses the Python standard library and Git.
It does not import or execute the analyzed project modules.

Include the updated reference when committing changes that
affect the generated documentation.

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
