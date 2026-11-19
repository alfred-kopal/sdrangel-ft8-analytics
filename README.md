# SDRangel FT8 Analytics

Open-source tools for archiving and analyzing SDRangel FT8/FT4 reception logs.

## Current status

Early development. The SQLite importer is functional; analytics and visualization are planned.

## Features

- Byte-exact archival of original log lines as SQLite BLOBs.
- Incremental, repeatable imports without duplicate records.
- SHA-256 verification of previously imported log lines.
- Separate storage of original records and parsed metadata.
- UTC timestamps, frequencies, SNR, timing offsets and message text.
- Parser version tracking and error reporting.

## Requirements

### Tested environment

| Component | Version |
| --- | --- |
| Operating system | openSUSE Tumbleweed 20261117 |
| SDRangel | 8.2.0 |
| FT8 decoder | Integrated `libft8.so`; no independent version identified |
| Python | 3.13.18 |
| SQLite | 3.54.1 |

### Minimum requirements

Python 3 with the required standard-library modules and compatible SDRangel FT8/FT4 text logs. Minimum supported versions have not yet been established. No external Python packages are currently required.

## Usage

Run `python3 ft8_import.py` from the project directory.

The current default input directory is `~/.local/share/f4exb/SDRangel/ft8/logs`.
The SQLite database is stored in `~/Projekte/ft8-analyse/ft8.sqlite`.
These paths are currently defined in the Python source.

## Import behavior

Records are identified by source file and line number. Existing records with matching checksums are skipped. Changed records generate a SHA-256 mismatch warning in `ft8_import.log`, are skipped without modifying the archived originals, and do not stop the import. The last line of the lexicographically newest log file is deferred until a subsequent import; earlier log files are imported completely.

## Database

- `ft8_raw`: original bytes, source location, SHA-256 and import timestamp.
- `ft8_decoded`: parsed fields, parser version and parsing errors.

## Limitations

Input paths are hardcoded; each log file is read into memory. Active-file detection relies on filename ordering. Scheduling, geographical analysis, antenna comparisons and dashboards are not yet implemented.

## Documentation

Technical source documentation will use two columns: source code and explanatory comments where necessary.

## Privacy

Reception logs may include callsigns and timestamps. Logs and SQLite databases are excluded from Git version control.

## License

Licensed under the MIT License. See [LICENSE](LICENSE) for the full license text.

## Automatic import with systemd

The optional `ft8_auto.py` controller queries the local SDRangel REST API at `http://127.0.0.1:8091/sdrangel`.

It starts the SQLite importer only when a receiving device is running and an FT8 demodulator has `logMessages` enabled. Otherwise, no import takes place.

The supplied systemd user units provide recurring execution:

- `systemd/ft8-import.service`: one-shot execution of `ft8_auto.py`.
- `systemd/ft8-import.timer`: starts the service 15 seconds after its previous run finishes; scheduling accuracy is configured to one second.

### Installation

Copy both unit files into `~/.config/systemd/user/`, then reload the systemd user manager and enable and start `ft8-import.timer`.

The supplied service assumes the project is located at `~/Projekte/ft8-analyse` and that Python is available at `/usr/bin/python3`. Adjust these paths when installing elsewhere. The service requires an active systemd user manager.

### Incremental import

The importer derives its progress from SQLite and seeks to the next unread byte position in the log. It retains the last line of the newest log file for a subsequent run. It checks the last archived line for changes and logs unexpected truncation or boundary changes without overwriting archived records. Older archived lines are not reverified during every incremental import.

### Tested automatic operation

The automatic importer was tested with SDRangel 8.2.0 on openSUSE Tumbleweed 20261117. Successful recurring runs were confirmed through the systemd user journal.

Automatic publication of analytics is not implemented yet.
