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
| SDRangel | 8.0.0-1.1 |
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
