# SDRangel FT8 Analytics

Open-source tools for archiving, analyzing and visualizing SDRangel
FT8/FT4 reception logs using SQLite, MQTT and Home Assistant.

## Current status

Operational development version, tested in a continuously running
reception environment.

Validation on 2026-12-07:

- 566,708 archived reception records.
- Successful incremental import and aggregation.
- Successful MQTT publication.
- Successful DXCC period snapshot dry run.
- Centralized TOML configuration.
- Automated execution using systemd user units.

## Features

- Byte-exact archival of original log lines as SQLite BLOBs.
- Incremental, repeatable imports without duplicate records.
- SHA-256 checksums for original records.
- Detection of unexpected changes at the import boundary.
- Separate storage of original records and parsed metadata.
- UTC timestamps, frequencies, SNR, timing offsets and message text.
- Parser version tracking and error reporting.
- Incremental reception and time interval aggregation.
- DXCC and callsign statistics.
- Daily, weekly and monthly geographical statistics.
- MQTT publication with retained messages and QoS 1.
- Home Assistant MQTT Discovery.
- Size-limited geographical MQTT snapshots.
- Double-buffered snapshot publication with SHA-256 manifests.
- Automatic execution controlled by the SDRangel REST API.
- Centralized configuration without external Python dependencies.

## Architecture

    SDRangel FT8/FT4 reception logs
                    |
                    v
              ft8_import.py
                    |
                    v
                SQLite
                    |
          +---------+----------+
          |                    |
     RX aggregation       DXCC aggregation
          |                    |
     FT8 statistics       Period statistics
          |                    |
          +---------+----------+
                    |
                   MQTT
                    |
              Home Assistant

The automatic controller executes the importer, reception aggregation,
DXCC aggregation, period aggregation and general MQTT publisher.

Geographical MQTT snapshots can be published separately.

## Components

| File | Purpose |
| --- | --- |
| ft8_config.py | Central configuration loader |
| ft8_auto.py | Automatic processing controller |
| ft8_import.py | Incremental SQLite importer |
| ft8_aggregate.py | Reception and time interval aggregation |
| ft8_country.py | DXCC and callsign resolution |
| ft8_country_aggregate.py | Incremental geographical aggregation |
| ft8_country_periods.py | Daily geographical aggregation |
| ft8_country_stats.py | Geographical statistics |
| ft8_country_period_mqtt.py | Period snapshot preparation |
| ft8_country_publish.py | Double-buffered geographical MQTT publisher |
| ft8_cty_update.py | CTY database update |
| ft8_mqtt.py | Reception statistics collection |
| ft8_publish.py | MQTT and Home Assistant publication |

## Requirements

### Tested environment

| Component | Version |
| --- | --- |
| Operating system | openSUSE Tumbleweed 20261117 |
| SDRangel | 8.2.0 |
| FT8 decoder | Integrated libft8.so |
| Python | 3.13.18 |
| SQLite | 3.54.1 |

### Software requirements

- Python 3.11 or newer, required for tomllib.
- Compatible SDRangel FT8/FT4 text logs.
- SQLite support in Python.
- mosquitto_pub and mosquitto_sub for MQTT integration.
- An accessible MQTT broker for publication.
- systemd user manager for optional automatic operation.
- CTY country data for DXCC resolution.

Python 3.11 is the minimum implied by the configuration loader.
Full compatibility with every supported Python version has not yet
been independently tested.

No external Python packages are currently required.

## Configuration

Default settings are stored in config.example.toml.

Create config.local.toml to override installation-specific settings.
Local values override the corresponding default values.

Example:

    [sdrangel]
    api = "http://127.0.0.1:8091/sdrangel"
    logdir = "~/.local/share/f4exb/SDRangel/ft8/logs"

    [mqtt]
    broker = "localhost"
    port = 1883
    topic_base = "sdrangel/ft8"

    [homeassistant]
    device_id = "sdrangel_ft8"
    device_name = "SDRangel FT8"
    entity_prefix = "sdrangel_ft8"

The SQLite database is stored as ft8.sqlite in the project directory.
CTY data is stored in data/cty.dat.

The local configuration file, reception data and SQLite database
are excluded from Git version control.

## Installation and usage

Clone the repository into a local project directory.

Create and adjust config.local.toml for your environment.

Initialize or update the CTY country database:

    python3 ft8_cty_update.py

Import reception records manually:

    python3 ft8_import.py

Run the automatic processing controller manually:

    python3 ft8_auto.py

The controller requires a running SDRangel receiving device and an
FT8 demodulator with message logging enabled.

## Import behavior

Records are identified by source file and line number.

The importer derives its progress from SQLite and seeks to the next
unread byte position. Previously archived original records are preserved.

Unexpected file truncation, changed import boundaries and checksum
conflicts are recorded in ft8_import.log.

The last line of the lexicographically newest log file is deferred
until a subsequent import. Older files are processed completely.

Older archived lines are not reverified during every incremental import.

## Database

The original reception archive contains:

- ft8_raw: original bytes, source location, SHA-256 and import timestamp.
- ft8_decoded: parsed fields, parser version and parsing errors.

Additional aggregation structures support reception statistics,
time intervals and geographical analysis.

The original reception archive is the authoritative data source.

## Automatic operation with systemd

The optional systemd user units provide recurring execution:

- systemd/ft8-import.service
- systemd/ft8-import.timer

Copy both unit files into ~/.config/systemd/user/.

Adjust the project directory and Python executable in the service
if necessary. The supplied service assumes the project is located
at ~/Projekte/ft8-analyse.

Reload and enable the units:

    systemctl --user daemon-reload
    systemctl --user enable --now ft8-import.timer

The timer schedules the next execution 15 seconds after the
previous service execution finishes.

Inspect operation using:

    journalctl --user -u ft8-import.service

## MQTT and Home Assistant

General reception statistics are published to:

    sdrangel/ft8/stats

Register Home Assistant MQTT Discovery entities explicitly:

    python3 ft8_publish.py --discovery

Subsequent executions update the retained statistics without
repeatedly publishing discovery configurations.

Keep device identifiers and entity prefixes stable to preserve
existing Home Assistant entities.

### Geographical statistics

Inspect geographical snapshots without modifying MQTT:

    python3 ft8_country_publish.py

Publish retained geographical snapshots explicitly:

    python3 ft8_country_publish.py --publish

The publisher prepares daily, weekly and monthly snapshots.

Payloads are limited to 4096 bytes. Snapshots are written to an
inactive buffer before the manifest is switched to the new buffer.

Each manifest contains snapshot metadata and a SHA-256 checksum
of the encoded chunks.

## Limitations and future development

- Active-file detection relies on filename ordering.
- Import boundary verification is not a complete archive audit.
- Minimum supported software versions require further testing.
- Automated regression tests are planned.
- Antenna and receiver comparisons are planned.
- Multiple SDRangel instances require further integration work.
- Geographical MQTT consumers must interpret the snapshot protocol.
- The supplied systemd service requires installation-specific paths.

## Documentation

The Python source is authoritative.

Additional technical documentation is available in docs/.

## Privacy

Reception logs may include callsigns, timestamps and local paths.

Reception logs, SQLite databases, local configuration files and
backup files are excluded from Git version control.

Do not commit credentials or personal reception data.

## License

Licensed under the MIT License.
See [LICENSE](LICENSE) for the full license text.
