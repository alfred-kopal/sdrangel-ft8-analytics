# Source Code Reference

Generated from `ft8_import.py`. The Python source is authoritative.

```python
#!/usr/bin/env python3
"""SDRangel FT8 importer: preserve raw log records and parsed metadata."""

# SHA-256 is used to detect modifications to previously archived log records.
import hashlib
# Checksum conflicts are written to a persistent warning log.
import logging
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

# Project, input and database paths are currently configured directly in the source.
BASE = Path.home() / "Projekte/ft8-analyse"
LOGDIR = Path.home() / ".local/share/f4exb/SDRangel/ft8/logs"
DB = BASE / "ft8.sqlite"

# The regular expression extracts the fixed fields of SDRangel FT8/FT4 log messages.
PATTERN = re.compile(
    r"^(\d{6}_\d{6})\s+"
    r"(\d+(?:\.\d+)?)\s+"
    r"(Rx|Tx)\s+(FT8|FT4)\s+"
    r"([+-]?\d+)\s+"
    r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s+"
    r"(\d+)\s*(.*)$"
)

# The database separates byte-exact original records from derived parser results.
SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS ft8_raw (
    id INTEGER PRIMARY KEY,
    source_file TEXT NOT NULL,
    source_line INTEGER NOT NULL,
    raw_data BLOB NOT NULL,
    sha256 TEXT NOT NULL,
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(source_file, source_line)
);

CREATE TABLE IF NOT EXISTS ft8_decoded (
    raw_id INTEGER PRIMARY KEY
        REFERENCES ft8_raw(id),
    parser_version INTEGER NOT NULL,
    timestamp_utc TEXT,
    frequency_mhz REAL,
    direction TEXT,
    mode TEXT,
    snr_db INTEGER,
    dt_seconds REAL,
    audio_offset_hz INTEGER,
    message TEXT,
    info TEXT,
    parse_error TEXT
);

CREATE INDEX IF NOT EXISTS idx_ft8_time
    ON ft8_decoded(timestamp_utc);

CREATE INDEX IF NOT EXISTS idx_ft8_frequency
    ON ft8_decoded(frequency_mhz);
"""


# Parse one log record without modifying the stored original bytes.
def decode_line(data):
    line = data.rstrip(b"\r\n").decode("utf-8", errors="replace")
    match = PATTERN.match(line)

    if not match:
        return (1, None, None, None, None, None,
                None, None, None, None, None, "Unknown log format")

    stamp, freq, direction, mode, snr, dt, offset, message = match.groups()

    try:
        utc = datetime.strptime(stamp, "%y%m%d_%H%M%S")
        utc = utc.replace(tzinfo=timezone.utc).isoformat()
    except ValueError as exc:
        return (1, None, None, None, None, None,
                None, None, None, message, None, str(exc))

    return (
        1, utc, float(freq), direction, mode,
        int(snr), float(dt), int(offset),
        message, None, None
    )


# Discover log files, initialize the database and process records incrementally.
def main():
    files = sorted(LOGDIR.glob("*.txt"))

    if not files:
        print("Keine FT8-Logdateien gefunden.")
        return

    BASE.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(filename=BASE / "ft8_import.log", level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")

    with sqlite3.connect(DB) as con:
        con.executescript(SCHEMA)

        inserted = 0
        existing = 0
        errors = 0

        for path in files:
            source = str(path.resolve())
            progress = con.execute(
                """SELECT COUNT(*), COALESCE(MAX(source_line), 0),
                          COALESCE(SUM(LENGTH(raw_data)), 0)
                   FROM ft8_raw WHERE source_file=?""",
                (source,)
            ).fetchone()
            count, last_line, offset = progress

            # Do not advance past missing archived lines.
            if count != last_line:
                logging.warning("Import gap: file=%s count=%d last=%d",
                                source, count, last_line)
                continue

            # Verify that the previous import still ends at the same bytes.
            previous = con.execute(
                """SELECT raw_data FROM ft8_raw
                   WHERE source_file=? AND source_line=?""",
                (source, last_line)
            ).fetchone()

            with path.open("rb") as handle:
                handle.seek(0, 2)
                size = handle.tell()
                if size < offset:
                    logging.warning("Log truncated: file=%s size=%d offset=%d",
                                    source, size, offset)
                    continue

                if previous:
                    data = previous[0]
                    handle.seek(offset - len(data))
                    if handle.read(len(data)) != data:
                        logging.warning("Log boundary changed: file=%s", source)
                        continue

                # Read only bytes not yet archived.
                handle.seek(offset)
                snapshot = handle.readlines()

                # Defer the final line of the active log file.
                if path == files[-1]:
                    snapshot = snapshot[:-1]

                for line_number, raw in enumerate(snapshot, last_line + 1):
                    # Calculate SHA-256 over the original bytes, including line endings.
                    digest = hashlib.sha256(raw).hexdigest()

                    row = con.execute(
                        """SELECT id, sha256 FROM ft8_raw
                           WHERE source_file=? AND source_line=?""",
                        (source, line_number)
                    ).fetchone()

                    if row:
                        # Log a checksum mismatch, preserve the archived record and continue processing.
                        if row[1] != digest:
                            logging.warning("SHA-256 mismatch: file=%s line=%d stored=%s current=%s", source, line_number, row[1], digest)
                            continue
                        existing += 1
                        continue

                    cur = con.execute(
                        # Insert the original log record before storing parsed metadata.
                        """INSERT INTO ft8_raw
                           (source_file, source_line, raw_data, sha256)
                           VALUES (?, ?, ?, ?)""",
                        (source, line_number, raw, digest)
                    )

                    # Decode the newly archived record using the current parser version.
                    parsed = decode_line(raw)

                    con.execute(
                        # Store parsed values and associate them with the original record.
                        """INSERT INTO ft8_decoded
                           (raw_id, parser_version, timestamp_utc,
                            frequency_mhz, direction, mode, snr_db,
                            dt_seconds, audio_offset_hz, message,
                            info, parse_error)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (cur.lastrowid, *parsed)
                    )

                    inserted += 1
                    if parsed[-1] is not None:
                        errors += 1

        print(f"Datenbank: {DB}")
        print(f"Neue Originaldatensätze: {inserted}")
        print(f"Bereits vorhanden: {existing}")
        print(f"Parserfehler: {errors}")


# Execute the importer only when this file is run as the main program.
if __name__ == "__main__":
    main()
```
