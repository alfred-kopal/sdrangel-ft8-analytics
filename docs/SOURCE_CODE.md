# Source Code Reference

Generated: 2026-12-07 13:06:55 UTC

The Python source files are authoritative.
This document contains a generated reference of all project modules.

## Module overview

| Module | Description |
| --- | --- |
| `ft8_aggregate.py` | Incremental, transaction-safe FT8 reception aggregation. |
| `ft8_auto.py` | Run the FT8 importer only when SDRangel FT8 logging is active. |
| `ft8_config.py` | Central configuration for SDRangel FT8 Analytics. |
| `ft8_country.py` | Resolve amateur-radio callsigns to CTY.DAT entities. |
| `ft8_country_aggregate.py` | Incremental country/callsign aggregation for SDRangel FT8. |
| `ft8_country_period_mqtt.py` | Build bounded MQTT payloads for FT8 DXCC period statistics. |
| `ft8_country_periods.py` | Incremental daily FT8 statistics by DXCC entity and callsign. |
| `ft8_country_publish.py` | Publish consistent, retained DXCC period snapshots via MQTT. |
| `ft8_country_stats.py` | Calculate FT8 reception statistics by CTY.DAT entity. |
| `ft8_cty_update.py` | Update CTY.DAT safely from the maintained upstream mirror. |
| `ft8_import.py` | SDRangel FT8 importer: preserve raw log records and parsed metadata. |
| `ft8_mqtt.py` | Prepare SDRangel FT8 reception statistics for MQTT/Home Assistant. |
| `ft8_publish.py` | Publish FT8 statistics to Home Assistant via MQTT Discovery. |

---

## ft8_aggregate.py

Incremental, transaction-safe FT8 reception aggregation.

**SHA-256:** `1f2e1d1666c01e6b147c529c834885cc2b8af7dd220fd42d770c5d1bd003adfe`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `aggregate` | 24 |  |

### Source code

```python
#!/usr/bin/env python3
"""Incremental, transaction-safe FT8 reception aggregation."""

import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).with_name("ft8.sqlite")

SCHEMA = (
    "CREATE TABLE IF NOT EXISTS ft8_agg_15m ("
    "bucket_utc TEXT PRIMARY KEY, "
    "rx_count INTEGER NOT NULL, "
    "snr_sum INTEGER NOT NULL, "
    "snr_min INTEGER NOT NULL, "
    "snr_max INTEGER NOT NULL);"
    "CREATE TABLE IF NOT EXISTS ft8_agg_progress ("
    "name TEXT PRIMARY KEY, "
    "last_raw_id INTEGER NOT NULL);"
)


def aggregate():
    # Keep aggregation and checkpoint updates in one transaction.
    with sqlite3.connect(DB, timeout=20) as db:
        # Initialize schema before starting the aggregation transaction.
        db.executescript(SCHEMA)
        # Lock for writing; aggregation and checkpoint commit together.
        db.execute("BEGIN IMMEDIATE")

        row = db.execute(
            "SELECT last_raw_id FROM ft8_agg_progress "
            "WHERE name = ?", ("15m",)
        ).fetchone()
        checkpoint = row[0] if row else 0

        # Process each decoded record only once.
        records = db.execute(
            "SELECT raw_id, timestamp_utc, snr_db, direction, "
            "parse_error FROM ft8_decoded "
            "WHERE raw_id > ? ORDER BY raw_id",
            (checkpoint,)
        ).fetchall()

        buckets = defaultdict(list)
        last_id = checkpoint
        accepted = 0

        for raw_id, stamp, snr, direction, error in records:
            last_id = raw_id
            if direction != "Rx" or error is not None or snr is None:
                continue

            # Normalize reception time to a 15-minute UTC bucket.
            dt = datetime.fromisoformat(stamp).astimezone(timezone.utc)
            dt = dt.replace(
                minute=(dt.minute // 15) * 15,
                second=0, microsecond=0
            )
            buckets[dt.isoformat()].append(snr)
            accepted += 1

        # Merge new observations into the existing time buckets.
        for bucket, values in buckets.items():
            db.execute(
                "INSERT INTO ft8_agg_15m "
                "(bucket_utc, rx_count, snr_sum, snr_min, snr_max) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(bucket_utc) DO UPDATE SET "
                "rx_count = rx_count + excluded.rx_count, "
                "snr_sum = snr_sum + excluded.snr_sum, "
                "snr_min = MIN(snr_min, excluded.snr_min), "
                "snr_max = MAX(snr_max, excluded.snr_max)",
                (bucket, len(values), sum(values),
                 min(values), max(values))
            )

        db.execute(
            "INSERT INTO ft8_agg_progress (name, last_raw_id) "
            "VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET "
            "last_raw_id = excluded.last_raw_id",
            ("15m", last_id)
        )

    print("Neue FT8-Empfangsdatensätze:", accepted)
    print("Aktualisierte Zeitintervalle:", len(buckets))
    print("Letzte verarbeitete Raw-ID:", last_id)


if __name__ == "__main__":
    aggregate()
```


---

## ft8_auto.py

Run the FT8 importer only when SDRangel FT8 logging is active.

**SHA-256:** `d45cd1282e7052e3dd63ebf95505f009a10637abb29c1911617ee92bd1a8b92a`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `api_get` | 15 |  |
| `main` | 20 |  |

### Source code

```python
#!/usr/bin/env python3
"""Run the FT8 importer only when SDRangel FT8 logging is active."""

import json
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from ft8_config import API
IMPORTER = Path(__file__).with_name("ft8_import.py")


def api_get(endpoint):
    with urlopen(API + endpoint, timeout=3) as response:
        return json.load(response)


def main():
    try:
        status = api_get("")
        devices = status.get("devicesetlist", {}).get("deviceSets", [])

        for device_index, device in enumerate(devices):
            if device.get("samplingDevice", {}).get("state") != "running":
                continue

            for channel in device.get("channels", []):
                if channel.get("id") != "FT8Demod":
                    continue

                channel_index = channel["index"]
                endpoint = f"/deviceset/{device_index}/channel/{channel_index}/settings"
                settings = api_get(endpoint).get("FT8DemodSettings", {})

                if settings.get("logMessages") == 1:
                    print("FT8-Protokollierung aktiv. Import wird gestartet.")
                    subprocess.run([sys.executable, str(IMPORTER)], check=True)

                    # Incrementally aggregate new FT8 receptions before publishing.
                    aggregator = Path(__file__).with_name("ft8_aggregate.py")
                    subprocess.run([sys.executable, str(aggregator)], check=True)

                    # Update the incremental DXCC/callsign statistics.
                    country_aggregator = Path(__file__).with_name(
                        "ft8_country_aggregate.py"
                    )
                    subprocess.run(
                        [sys.executable, str(country_aggregator)],
                        check=True,
                    )

                    # Update daily DXCC/callsign statistics incrementally.
                    period_aggregator = Path(__file__).with_name(
                        "ft8_country_periods.py"
                    )
                    subprocess.run(
                        [sys.executable, str(period_aggregator)],
                        check=True,
                    )

                    # Publish updated reception statistics to Home Assistant.
                    publisher = Path(__file__).with_name("ft8_publish.py")
                    subprocess.run([sys.executable, str(publisher)], check=True)
                    return

        print("Keine aktive FT8-Protokollierung. Kein Import.")

    except (HTTPError, URLError, TimeoutError) as exc:
        print(f"SDRangel nicht erreichbar: {exc}. Kein Import.")


if __name__ == "__main__":
    main()
```


---

## ft8_config.py

Central configuration for SDRangel FT8 Analytics.

**SHA-256:** `7652deffab558da88a6db839068cfc30c8360ebde6dd6fcf50f971c1249b5e41`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |

### Source code

```python
"""Central configuration for SDRangel FT8 Analytics."""

from pathlib import Path
import tomllib

ROOT = Path(__file__).resolve().parent

with (ROOT / "config.example.toml").open("rb") as f:
    CONFIG = tomllib.load(f)

local = ROOT / "config.local.toml"

if local.exists():
    with local.open("rb") as f:
        for section, values in tomllib.load(f).items():
            CONFIG.setdefault(section, {}).update(values)

DB = ROOT / "ft8.sqlite"
LOGDIR = Path(CONFIG["sdrangel"]["logdir"]).expanduser()
API = CONFIG["sdrangel"]["api"].rstrip("/")

BROKER = CONFIG["mqtt"]["broker"]
PORT = int(CONFIG["mqtt"]["port"])
TOPIC_BASE = CONFIG["mqtt"]["topic_base"].rstrip("/")

HA_DEVICE_ID = CONFIG["homeassistant"]["device_id"]
HA_DEVICE_NAME = CONFIG["homeassistant"]["device_name"]
HA_ENTITY_PREFIX = CONFIG["homeassistant"]["entity_prefix"]
```


---

## ft8_country.py

Resolve amateur-radio callsigns to CTY.DAT entities.

**SHA-256:** `f6c9166861bacd9c07d5087abd512211e5905e3da362e9215caa62f7d3d5050a`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |

### Source code

```python
#!/usr/bin/env python3
"""Resolve amateur-radio callsigns to CTY.DAT entities."""

import re
from pathlib import Path

CTY_FILE = Path(__file__).with_name("data") / "cty.dat"

# CTY.DAT alias modifiers override zone or geographical metadata.
MODIFIER = re.compile(r"[({<~\[]")


class CountryDatabase:
    def __init__(self, path=CTY_FILE):
        self.exact = {}
        self.prefixes = {}
        self.entities = 0
        self._load(path)

    def _load(self, path):
        text = Path(path).read_text(encoding="utf-8-sig")
        blocks = text.split(";")

        for block in blocks:
            lines = [line.strip() for line in block.splitlines()
                     if line.strip()]
            if not lines:
                continue

            header = lines[0].split(":")
            if len(header) < 8:
                raise ValueError(f"Invalid CTY header: {lines[0]}")

            country = header[0].strip()
            primary = header[7].strip().lstrip("*")

            self.entities += 1
            aliases = ",".join(lines[1:]).split(",")
            aliases.append(primary)

            for alias in aliases:
                alias = alias.strip()
                if not alias:
                    continue

                exact = alias.startswith("=")
                alias = alias.lstrip("=")
                alias = MODIFIER.split(alias, maxsplit=1)[0]
                alias = alias.upper().strip()

                if not alias:
                    continue

                table = self.exact if exact else self.prefixes

                # CTY.DAT specifies first-match precedence.
                table.setdefault(alias, country)

        if self.entities < 200 or len(self.prefixes) < 500:
            raise ValueError("CTY.DAT appears incomplete")

    def _prefix_lookup(self, call):
        """Return the longest matching CTY.DAT prefix."""
        for length in range(len(call), 0, -1):
            country = self.prefixes.get(call[:length])
            if country:
                return country
        return None

    def lookup(self, callsign):
        """Resolve a callsign, including common portable designators."""
        call = callsign.strip().upper()

        if not call:
            return None

        # Explicit CTY.DAT exceptions always take precedence.
        if call in self.exact:
            return self.exact[call]

        parts = call.split("/")

        if len(parts) == 2:
            left, right = parts

            # Non-geographical operating suffixes.
            operating = {
                "P", "M", "MM", "AM", "QRP", "QRPP",
            }

            # A geographical designator must contain a letter and
            # be shorter than a normal callsign.
            def geographic(part):
                return (
                    2 <= len(part) <= 4
                    and part.isalnum()
                    and any(c.isalpha() for c in part)
                    and part not in operating
                    and self._prefix_lookup(part) is not None
                )

            # Prefix/callsign: operating country comes first.
            if geographic(left) and len(right) > len(left):
                return self._prefix_lookup(left)

            # Callsign/prefix: operating country comes last.
            if geographic(right) and len(left) > len(right):
                return self._prefix_lookup(right)

            # Ordinary portable suffixes retain the base country.
            if right in operating:
                return self._prefix_lookup(left)

        return self._prefix_lookup(call)


if __name__ == "__main__":
    db = CountryDatabase()
    print("DXCC/CTY entities:", db.entities)
    print("Prefix entries:", len(db.prefixes))
    print("Exact callsigns:", len(db.exact))

    for call in ("DL3MIB", "EA1KP", "SP8WB", "TA4INO",
                 "YO6LM", "K1ABC", "JA1ABC", "ZZZZZZ"):
        print(f"{call:12} -> {db.lookup(call) or 'Unknown'}")
```


---

## ft8_country_aggregate.py

Incremental country/callsign aggregation for SDRangel FT8.

**SHA-256:** `68d5ad0ee9a38332ac5aa3ba25e7af4b98c99f2fbff8cc7b43b81c12da1462e7`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `fingerprint` | 34 | Track CTY data and both classification implementations. |
| `aggregate` | 48 |  |

### Source code

```python
#!/usr/bin/env python3
"""Incremental country/callsign aggregation for SDRangel FT8."""

import hashlib
import sqlite3
from pathlib import Path

from ft8_country import CTY_FILE, CountryDatabase
from ft8_country_stats import sender

ROOT = Path(__file__).resolve().parent
DB = ROOT / "ft8.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ft8_country_callsigns (
    country TEXT NOT NULL,
    callsign TEXT NOT NULL,
    rx_count INTEGER NOT NULL,
    snr_sum INTEGER NOT NULL,
    snr_count INTEGER NOT NULL,
    last_rx_utc TEXT,
    PRIMARY KEY (country, callsign)
);

CREATE TABLE IF NOT EXISTS ft8_country_progress (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_raw_id INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    unclassified INTEGER NOT NULL
);
"""


def fingerprint():
    """Track CTY data and both classification implementations."""
    h = hashlib.sha256()

    for path in (
        CTY_FILE,
        ROOT / "ft8_country.py",
        ROOT / "ft8_country_stats.py",
    ):
        h.update(path.read_bytes())

    return h.hexdigest()


def aggregate():
    reference = fingerprint()
    cty = CountryDatabase()

    with sqlite3.connect(DB, timeout=30) as db:
        # executescript can commit an existing transaction.
        # Therefore schema initialization precedes BEGIN.
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")

        progress = db.execute("""
            SELECT last_raw_id, fingerprint, unclassified
            FROM ft8_country_progress WHERE id = 1
        """).fetchone()

        rebuild = progress is None or progress[1] != reference

        if rebuild:
            db.execute("DELETE FROM ft8_country_callsigns")
            checkpoint = 0
            unclassified = 0
        else:
            checkpoint = progress[0]
            unclassified = progress[2]

        processed = 0
        classified = 0
        last_id = checkpoint

        rows = db.execute("""
            SELECT raw_id, timestamp_utc, message, snr_db,
                   direction, parse_error
            FROM ft8_decoded
            WHERE raw_id > ?
            ORDER BY raw_id
        """, (checkpoint,))

        for raw_id, timestamp, message, snr, direction, error in rows:
            last_id = raw_id

            if direction != "Rx" or error is not None:
                continue

            processed += 1
            call = sender(message) if message else None
            country = cty.lookup(call) if call else None

            if not country:
                unclassified += 1
                continue

            classified += 1
            db.execute("""
                INSERT INTO ft8_country_callsigns
                    (country, callsign, rx_count, snr_sum,
                     snr_count, last_rx_utc)
                VALUES (?, ?, 1, ?, ?, ?)
                ON CONFLICT(country, callsign) DO UPDATE SET
                    rx_count = rx_count + 1,
                    snr_sum = snr_sum + excluded.snr_sum,
                    snr_count = snr_count + excluded.snr_count,
                    last_rx_utc = CASE
                        WHEN last_rx_utc IS NULL
                          OR excluded.last_rx_utc > last_rx_utc
                        THEN excluded.last_rx_utc
                        ELSE last_rx_utc
                    END
            """, (
                country, call,
                snr if snr is not None else 0,
                1 if snr is not None else 0,
                timestamp,
            ))

        db.execute("""
            INSERT INTO ft8_country_progress
                (id, last_raw_id, fingerprint, unclassified)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                last_raw_id = excluded.last_raw_id,
                fingerprint = excluded.fingerprint,
                unclassified = excluded.unclassified
        """, (last_id, reference, unclassified))

    print("Neuberechnung:", "Ja" if rebuild else "Nein")
    print("Neue RX-Telegramme:", processed)
    print("Davon zugeordnet:", classified)
    print("Nicht zugeordnet (gesamt):", unclassified)
    print("Letzte Raw-ID:", last_id)


if __name__ == "__main__":
    aggregate()
```


---

## ft8_country_period_mqtt.py

Build bounded MQTT payloads for FT8 DXCC period statistics.

**SHA-256:** `e200ff80844e85d90a21d800e5296034af04fb114e6f44e2a86e8ec3964b071d`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `encode` | 15 |  |
| `periods` | 21 |  |
| `collect` | 35 |  |
| `split_payload` | 50 | Split without dropping countries or exceeding MQTT payload size. |
| `build_messages` | 87 |  |

### Source code

```python
#!/usr/bin/env python3
"""Build bounded MQTT payloads for FT8 DXCC period statistics."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB = Path(__file__).with_name("ft8.sqlite")
MAX_PAYLOAD = 4096
from ft8_config import TOPIC_BASE as MQTT_TOPIC_BASE
TOPIC_BASE = f"{MQTT_TOPIC_BASE}/countries"


def encode(value):
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")


def periods(now=None):
    today = (now or datetime.now(timezone.utc)).date()
    monday = today - timedelta(days=today.weekday())
    month = today.replace(day=1)
    next_month = (month.replace(day=28) +
                  timedelta(days=4)).replace(day=1)

    return {
        "day": (today, today + timedelta(days=1)),
        "week": (monday, monday + timedelta(days=7)),
        "month": (month, next_month),
    }


def collect(db, start, end):
    rows = db.execute("""
        SELECT country, SUM(rx_count), COUNT(DISTINCT callsign)
        FROM ft8_country_daily
        WHERE day_utc >= ? AND day_utc < ?
        GROUP BY country
        ORDER BY SUM(rx_count) DESC, country
    """, (start.isoformat(), end.isoformat())).fetchall()

    return [
        {"country": country, "rx": rx, "calls": calls}
        for country, rx, calls in rows
    ]


def split_payload(period, start, end, countries):
    """Split without dropping countries or exceeding MQTT payload size."""
    chunks = []
    current = []

    def package(items, index):
        return {
            "period": period,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "index": index,
            "countries": items,
        }

    for country in countries:
        candidate = current + [country]
        if len(encode(package(candidate, len(chunks)))) > MAX_PAYLOAD:
            if not current:
                raise ValueError("Single DXCC entry exceeds payload limit")
            chunks.append(package(current, len(chunks)))
            current = [country]
        else:
            current = candidate

    if current or not chunks:
        chunks.append(package(current, len(chunks)))

    for chunk in chunks:
        if len(encode(chunk)) > MAX_PAYLOAD:
            raise ValueError("MQTT payload exceeds configured limit")

    if sum(len(chunk["countries"]) for chunk in chunks) != len(countries):
        raise AssertionError("DXCC entries lost during chunking")

    return chunks


def build_messages(now=None):
    result = {}

    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as db:
        for period, (start, end) in periods(now).items():
            countries = collect(db, start, end)
            chunks = split_payload(period, start, end, countries)

            result[period] = {
                "chunks": chunks,
                "total_countries": len(countries),
                "total_rx": sum(row["rx"] for row in countries),
            }

    return result


if __name__ == "__main__":
    result = build_messages()

    for period, data in result.items():
        print(
            f"{period:5}: "
            f"{data['total_countries']:3} DXCC-Gebiete, "
            f"{data['total_rx']:6} Telegramme, "
            f"{len(data['chunks'])} MQTT-Paket(e)"
        )

        for index, chunk in enumerate(data["chunks"]):
            print(
                f"  {TOPIC_BASE}/{period}/{index}: "
                f"{len(encode(chunk))} Bytes, "
                f"{len(chunk['countries'])} Gebiete"
            )

    print("\nMQTT-Paketgrößenprüfung: OK")
```


---

## ft8_country_periods.py

Incremental daily FT8 statistics by DXCC entity and callsign.

Daily records provide exact distinct-callsign counts for arbitrary
weekly and monthly UTC date ranges without double-counting stations.

**SHA-256:** `4d4d2f67f8450e55b1f82d0b7fc26a605e2ed015481f8f85f9cde35c9e555ca4`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `fingerprint` | 41 | Invalidate aggregate when country data or parsing rules change. |
| `aggregate` | 55 |  |

### Source code

```python
#!/usr/bin/env python3
"""Incremental daily FT8 statistics by DXCC entity and callsign.

Daily records provide exact distinct-callsign counts for arbitrary
weekly and monthly UTC date ranges without double-counting stations.
"""

import hashlib
import sqlite3
from pathlib import Path

from ft8_country import CTY_FILE, CountryDatabase
from ft8_country_stats import sender

ROOT = Path(__file__).resolve().parent
DB = ROOT / "ft8.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ft8_country_daily (
    day_utc TEXT NOT NULL,
    country TEXT NOT NULL,
    callsign TEXT NOT NULL,
    rx_count INTEGER NOT NULL,
    snr_sum INTEGER NOT NULL,
    snr_count INTEGER NOT NULL,
    PRIMARY KEY (day_utc, country, callsign)
);

CREATE INDEX IF NOT EXISTS idx_ft8_country_daily_country
    ON ft8_country_daily(country, day_utc);

CREATE TABLE IF NOT EXISTS ft8_country_daily_progress (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    last_raw_id INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    unclassified INTEGER NOT NULL
);
"""


def fingerprint():
    """Invalidate aggregate when country data or parsing rules change."""
    h = hashlib.sha256()

    for path in (
        CTY_FILE,
        ROOT / "ft8_country.py",
        ROOT / "ft8_country_stats.py",
    ):
        h.update(path.read_bytes())

    return h.hexdigest()


def aggregate():
    reference = fingerprint()
    cty = CountryDatabase()

    with sqlite3.connect(DB, timeout=30) as db:
        db.executescript(SCHEMA)

        # Aggregate data and checkpoint must commit atomically.
        db.execute("BEGIN IMMEDIATE")

        progress = db.execute("""
            SELECT last_raw_id, fingerprint, unclassified
            FROM ft8_country_daily_progress
            WHERE id = 1
        """).fetchone()

        rebuild = progress is None or progress[1] != reference

        if rebuild:
            db.execute("DELETE FROM ft8_country_daily")
            checkpoint = 0
            unclassified = 0
        else:
            checkpoint = progress[0]
            unclassified = progress[2]

        processed = 0
        classified = 0
        last_id = checkpoint

        # Collect increments per day, entity and callsign in memory
        # before applying them to SQLite.
        increments = {}

        rows = db.execute("""
            SELECT raw_id, timestamp_utc, message, snr_db,
                   direction, parse_error
            FROM ft8_decoded
            WHERE raw_id > ?
            ORDER BY raw_id
        """, (checkpoint,))

        for raw_id, timestamp, message, snr, direction, error in rows:
            last_id = raw_id

            if direction != "Rx" or error is not None:
                continue

            processed += 1
            call = sender(message) if message else None
            country = cty.lookup(call) if call else None

            if not country or not timestamp:
                unclassified += 1
                continue

            day = timestamp[:10]
            key = (day, country, call)

            if key not in increments:
                increments[key] = [0, 0, 0]

            entry = increments[key]
            entry[0] += 1

            if snr is not None:
                entry[1] += snr
                entry[2] += 1

            classified += 1

        db.executemany("""
            INSERT INTO ft8_country_daily
                (day_utc, country, callsign,
                 rx_count, snr_sum, snr_count)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(day_utc, country, callsign)
            DO UPDATE SET
                rx_count = rx_count + excluded.rx_count,
                snr_sum = snr_sum + excluded.snr_sum,
                snr_count = snr_count + excluded.snr_count
        """, [
            (*key, *values)
            for key, values in increments.items()
        ])

        db.execute("""
            INSERT INTO ft8_country_daily_progress
                (id, last_raw_id, fingerprint, unclassified)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                last_raw_id = excluded.last_raw_id,
                fingerprint = excluded.fingerprint,
                unclassified = excluded.unclassified
        """, (last_id, reference, unclassified))

    print("Neuberechnung:", "Ja" if rebuild else "Nein")
    print("Neue RX-Telegramme:", processed)
    print("Davon zugeordnet:", classified)
    print("Nicht zugeordnet (gesamt):", unclassified)
    print("Aktualisierte Tages-/Rufzeichen-Kombinationen:",
          len(increments))
    print("Letzte Raw-ID:", last_id)


if __name__ == "__main__":
    aggregate()
```


---

## ft8_country_publish.py

Publish consistent, retained DXCC period snapshots via MQTT.

**SHA-256:** `d484fbf8dac50677a1702781fb31a57c225a2efde5680219412acc1c8be6b2e6`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `mqtt_publish` | 19 |  |
| `current_slot` | 35 | Read the retained manifest to determine the inactive slot. |
| `make_chunks` | 66 | Build size-bounded chunks with an explicit snapshot identifier. |
| `prepare` | 101 | Read all periods from one consistent SQLite snapshot. |
| `publish_period` | 129 |  |
| `main` | 158 |  |

### Source code

```python
#!/usr/bin/env python3
"""Publish consistent, retained DXCC period snapshots via MQTT."""

import argparse
import hashlib
import json
import subprocess
import uuid

from ft8_country_period_mqtt import (
    TOPIC_BASE, MAX_PAYLOAD, collect, encode, periods,
)
import sqlite3
from ft8_country_period_mqtt import DB

from ft8_config import BROKER, PORT


def mqtt_publish(topic, payload):
    subprocess.run(
        [
            "mosquitto_pub",
            "-h", BROKER,
            "-p", str(PORT),
            "-t", topic,
            "-m", payload.decode("utf-8"),
            "-q", "1",
            "-r",
        ],
        check=True,
        timeout=10,
    )


def current_slot(period):
    """Read the retained manifest to determine the inactive slot."""
    topic = f"{TOPIC_BASE}/{period}/manifest"

    result = subprocess.run(
        [
            "mosquitto_sub",
            "-h", BROKER,
            "-p", str(PORT),
            "-t", topic,
            "-C", "1",
            "-W", "2",
        ],
        capture_output=True,
        timeout=6,
    )

    if result.returncode == 27:
        return None

    result.check_returncode()

    manifest = json.loads(result.stdout)
    slot = manifest.get("slot")

    if slot not in ("a", "b"):
        raise ValueError("Invalid retained MQTT manifest")

    return slot


def make_chunks(period, start, end, countries, snapshot):
    """Build size-bounded chunks with an explicit snapshot identifier."""
    chunks = []
    current = []

    def package(items, index):
        return {
            "snapshot": snapshot,
            "period": period,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "index": index,
            "countries": items,
        }

    for country in countries:
        candidate = package(current + [country], len(chunks))

        if len(encode(candidate)) > MAX_PAYLOAD:
            if not current:
                raise ValueError("Single country exceeds payload limit")
            chunks.append(package(current, len(chunks)))
            current = [country]
        else:
            current.append(country)

    if current or not chunks:
        chunks.append(package(current, len(chunks)))

    assert sum(len(c["countries"]) for c in chunks) == len(countries)
    assert all(len(encode(c)) <= MAX_PAYLOAD for c in chunks)

    return chunks


def prepare():
    """Read all periods from one consistent SQLite snapshot."""
    result = {}

    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as db:
        db.execute("BEGIN")

        for period, (start, end) in periods().items():
            countries = collect(db, start, end)
            snapshot = uuid.uuid4().hex
            chunks = make_chunks(
                period, start, end, countries, snapshot
            )
            encoded = [encode(chunk) for chunk in chunks]

            result[period] = {
                "snapshot": snapshot,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "countries": len(countries),
                "rx": sum(row["rx"] for row in countries),
                "chunks": encoded,
                "sha256": hashlib.sha256(b"".join(encoded)).hexdigest(),
            }

    return result


def publish_period(period, data):
    active = current_slot(period)
    inactive = "b" if active == "a" else "a"

    # Publish the complete inactive buffer first.
    for index, payload in enumerate(data["chunks"]):
        topic = f"{TOPIC_BASE}/{period}/{inactive}/{index}"
        mqtt_publish(topic, payload)

    # Switching the manifest makes the new snapshot authoritative.
    manifest = {
        "snapshot": data["snapshot"],
        "slot": inactive,
        "chunks": len(data["chunks"]),
        "countries": data["countries"],
        "rx": data["rx"],
        "start": data["start"],
        "end": data["end"],
        "sha256": data["sha256"],
    }

    mqtt_publish(
        f"{TOPIC_BASE}/{period}/manifest",
        encode(manifest),
    )

    print(f"{period}: Slot {inactive} veröffentlicht")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--publish",
        action="store_true",
        help="Publish retained MQTT snapshots",
    )
    args = parser.parse_args()

    data = prepare()

    for period, item in data.items():
        print(
            f"{period:5}: "
            f"{item['countries']:3} Gebiete, "
            f"{item['rx']:6} Telegramme, "
            f"{len(item['chunks'])} Paket(e), "
            f"SHA256={item['sha256'][:16]}..."
        )

        if args.publish:
            publish_period(period, item)

    if not args.publish:
        print("Trockenlauf erfolgreich. MQTT unverändert.")


if __name__ == "__main__":
    main()
```


---

## ft8_country_stats.py

Calculate FT8 reception statistics by CTY.DAT entity.

**SHA-256:** `b27e587ab821f967fda8185c851239b1878cc417a710b1c53a5b2795bd4e07cb`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `valid_call` | 14 | Perform basic syntax checks on a decoded callsign. |
| `sender` | 26 | Extract the transmitting callsign from common FT8 messages. |
| `collect_country_stats` | 50 | Read reception data and group it by CTY.DAT entity. |

### Source code

```python
#!/usr/bin/env python3
"""Calculate FT8 reception statistics by CTY.DAT entity."""

import json
import sqlite3
from collections import defaultdict
from pathlib import Path

from ft8_country import CountryDatabase

DB = Path(__file__).with_name("ft8.sqlite")


def valid_call(value):
    """Perform basic syntax checks on a decoded callsign."""
    return (
        bool(value)
        and all(c.isalnum() or c == "/" for c in value)
        and any(c.isalpha() for c in value)
        and any(c.isdigit() for c in value)
        and not value.startswith("/")
        and not value.endswith("/")
    )


def sender(message):
    """Extract the transmitting callsign from common FT8 messages."""
    words = message.strip().upper().split()

    if not words:
        return None

    if words[0] == "CQ":
        if len(words) == 2:
            candidate = words[1]
        elif len(words) == 3:
            candidate = words[1] if valid_call(words[1]) else words[2]
        elif len(words) == 4:
            candidate = words[2]
        else:
            return None
    elif len(words) in (2, 3):
        candidate = words[1]
    else:
        return None

    return candidate if valid_call(candidate) else None


def collect_country_stats():
    """Read reception data and group it by CTY.DAT entity."""
    cty = CountryDatabase()
    countries = defaultdict(lambda: {
        "telegrams": 0,
        "stations": set(),
        "snr_sum": 0,
        "snr_count": 0,
        "last_rx_utc": None,
    })

    total = 0
    unclassified = 0

    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as db:
        rows = db.execute("""
            SELECT timestamp_utc, message, snr_db
            FROM ft8_decoded
            WHERE direction = 'Rx'
              AND parse_error IS NULL
              AND message IS NOT NULL
        """)

        for timestamp, message, snr in rows:
            total += 1
            call = sender(message)
            country = cty.lookup(call) if call else None

            if not country:
                unclassified += 1
                continue

            entry = countries[country]
            entry["telegrams"] += 1
            entry["stations"].add(call)

            if snr is not None:
                entry["snr_sum"] += snr
                entry["snr_count"] += 1

            if timestamp and (
                entry["last_rx_utc"] is None
                or timestamp > entry["last_rx_utc"]
            ):
                entry["last_rx_utc"] = timestamp

    result = []

    for country, entry in countries.items():
        average = (
            round(entry["snr_sum"] / entry["snr_count"], 1)
            if entry["snr_count"] else None
        )

        result.append({
            "country": country,
            "telegrams": entry["telegrams"],
            "stations": len(entry["stations"]),
            "avg_snr": average,
            "last_rx_utc": entry["last_rx_utc"],
        })

    result.sort(key=lambda item: item["telegrams"], reverse=True)

    return {
        "total": total,
        "classified": total - unclassified,
        "unclassified": unclassified,
        "countries": result,
    }


if __name__ == "__main__":
    result = collect_country_stats()

    print("Telegramme:", result["total"])
    print("Zugeordnet:", result["classified"])
    print("Nicht zugeordnet:", result["unclassified"])
    print("DXCC-Gebiete:", len(result["countries"]))

    print("\nTop 20 DXCC-Gebiete:\n")
    print(
        f"{'Land':30} {'Telegramme':>10} "
        f"{'Stationen':>10} {'Ø SNR':>8}"
    )
    print("-" * 64)

    for item in result["countries"][:20]:
        snr = (
            f"{item['avg_snr']:.1f}"
            if item["avg_snr"] is not None else "-"
        )
        print(
            f"{item['country'][:30]:30} "
            f"{item['telegrams']:10} "
            f"{item['stations']:10} "
            f"{snr:>8}"
        )
```


---

## ft8_cty_update.py

Update CTY.DAT safely from the maintained upstream mirror.

**SHA-256:** `7dad788c7cad499de9b0e9dc70748139a70667ada27c3feb98d21a13a14afbed`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `digest` | 16 |  |
| `validate` | 20 |  |
| `main` | 31 |  |

### Source code

```python
#!/usr/bin/env python3
"""Update CTY.DAT safely from the maintained upstream mirror."""

import hashlib
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

TARGET = Path(__file__).with_name("data") / "cty.dat"
URL = "https://raw.githubusercontent.com/tyler4096/cty-mirror/main/cty.dat"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def validate(data):
    if not 100_000 <= len(data) <= 2_000_000:
        raise ValueError("Implausible Dateigroesse")

    if b"Germany:" not in data or b";" not in data:
        raise ValueError("Ungueltiges CTY.DAT-Format")

    if data.count(b";") < 200:
        raise ValueError("Zu wenige DXCC-Eintraege")


def main():
    request = Request(
        URL,
        headers={"User-Agent": "SDRangel-FT8-Analytics/1.0"}
    )

    with urlopen(request, timeout=30) as response:
        data = response.read(2_000_001)

    validate(data)

    old = TARGET.read_bytes() if TARGET.exists() else None

    if old is not None and digest(old) == digest(data):
        print("CTY.DAT ist unveraendert.")
        return

    TARGET.parent.mkdir(parents=True, exist_ok=True)

    if old is not None:
        backup = TARGET.with_name(
            "cty.dat.bak." +
            datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        )
        shutil.copy2(TARGET, backup)
        print("Sicherung:", backup)

    fd, tempname = tempfile.mkstemp(
        prefix=".cty-", dir=TARGET.parent
    )

    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())

        os.replace(tempname, TARGET)
    finally:
        if os.path.exists(tempname):
            os.unlink(tempname)

    print("CTY.DAT aktualisiert.")
    print("Groesse:", len(data), "Bytes")
    print("SHA256:", digest(data))


if __name__ == "__main__":
    main()
```


---

## ft8_import.py

SDRangel FT8 importer: preserve raw log records and parsed metadata.

**SHA-256:** `92e125ecdc215d40b7d496f2709ec35d6dbab60cbb84b23d14ec7b32f8156110`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `decode_line` | 65 |  |
| `main` | 90 |  |

### Source code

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
from ft8_config import ROOT as BASE, LOGDIR, DB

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


---

## ft8_mqtt.py

Prepare SDRangel FT8 reception statistics for MQTT/Home Assistant.

**SHA-256:** `f367e457c9eb5be425fa6bcc38eeb60517a4c61fc9aef9ca8807682ffe6b8cee`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `collect_stats` | 12 |  |

### Source code

```python
#!/usr/bin/env python3
"""Prepare SDRangel FT8 reception statistics for MQTT/Home Assistant."""

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB = Path(__file__).with_name("ft8.sqlite")


def collect_stats():
    # Use UTC consistently with the SDRangel log timestamps.
    today = datetime.now(timezone.utc).date().isoformat()

    # Read the existing archive without modifying reception records.
    with sqlite3.connect(f"file:{DB}?mode=ro", uri=True) as con:
        total, today_count, avg_snr = con.execute(
            """SELECT COUNT(*),
                      COUNT(CASE WHEN substr(timestamp_utc, 1, 10) = ? THEN 1 END),
                      AVG(CASE WHEN substr(timestamp_utc, 1, 10) = ?
                                   THEN snr_db END)
               FROM ft8_decoded
               WHERE direction = 'Rx' AND parse_error IS NULL""",
            (today, today)
        ).fetchone()

        # Read the current and last completed 15-minute UTC buckets.
        now = datetime.now(timezone.utc)
        current_bucket = now.replace(
            minute=(now.minute // 15) * 15,
            second=0,
            microsecond=0,
        )
        previous_bucket = current_bucket - timedelta(minutes=15)

        interval_rows = dict(con.execute(
            """SELECT bucket_utc, rx_count
               FROM ft8_agg_15m
               WHERE bucket_utc IN (?, ?)""",
            (current_bucket.isoformat(), previous_bucket.isoformat()),
        ).fetchall())

        # Use the archive ID to identify the most recently imported reception.
        latest = con.execute(
            """SELECT timestamp_utc, message
               FROM ft8_decoded
               WHERE direction = 'Rx' AND parse_error IS NULL
               ORDER BY raw_id DESC LIMIT 1"""
        ).fetchone()

    return {
        "total_rx": total,
        "today_rx": today_count,
        "rx_15m_current": interval_rows.get(current_bucket.isoformat(), 0),
        "rx_15m_last": interval_rows.get(previous_bucket.isoformat(), 0),
        "today_avg_snr": round(avg_snr, 1) if avg_snr is not None else None,
        "last_message": latest[1] if latest else None,
        "last_rx_utc": latest[0] if latest else None,
    }


if __name__ == "__main__":
    print(json.dumps(collect_stats(), ensure_ascii=False, indent=2))
```


---

## ft8_publish.py

Publish FT8 statistics to Home Assistant via MQTT Discovery.

**SHA-256:** `26e6a1220d6bc4c1bc7622f7e37cfd25f8821b7c6623321dcd4acca64c76da29`

### Function reference

| Function | Line | Description |
| --- | ---: | --- |
| `publish` | 33 |  |
| `main` | 46 |  |

### Source code

```python
#!/usr/bin/env python3
"""Publish FT8 statistics to Home Assistant via MQTT Discovery."""

import json
import subprocess
import sys
from ft8_mqtt import collect_stats

from ft8_config import (
    BROKER, PORT, TOPIC_BASE,
    HA_DEVICE_ID, HA_DEVICE_NAME, HA_ENTITY_PREFIX,
)
STATE_TOPIC = f"{TOPIC_BASE}/stats"

DEVICE = {
    "identifiers": [HA_DEVICE_ID],
    "name": HA_DEVICE_NAME,
    "manufacturer": "SDRangel",
    "model": "FT8 Demodulator",
}

SENSORS = {
    "total_rx": ("Telegramme gesamt", None, None, None),
    "today_rx": ("Telegramme heute", None, None, None),
    "rx_15m_current": ("Telegramme aktuelles 15-Minuten-Intervall", None, "measurement", None),
    "rx_15m_last": ("Telegramme letztes 15-Minuten-Intervall", None, "measurement", None),
    "today_avg_snr": ("SNR Durchschnitt heute", "dB", "measurement", None),
    "last_message": ("Letzte Nachricht", None, None, None),
    "last_rx_utc": ("Letzter Empfang", None, None, "timestamp"),
}


def publish(topic, payload):
    # Publish retained data with QoS 1 and check the broker response.
    subprocess.run(
        [
            "mosquitto_pub", "-h", BROKER, "-p", str(PORT),
            "-t", topic, "-m", json.dumps(payload, ensure_ascii=False),
            "-q", "1", "-r",
        ],
        check=True,
        timeout=10,
    )


def main():
    # Discovery is retained by MQTT; publish only when explicitly requested.
    if "--discovery" in sys.argv[1:]:
        # Register stable Home Assistant entities.
        for key, (name, unit, state_class, device_class) in SENSORS.items():
            config = {
                "name": name,
                "unique_id": HA_ENTITY_PREFIX + "_" + key,
                "state_topic": STATE_TOPIC,
                "value_template": "{{ value_json." + key + " }}",
                "device": DEVICE,
            }
            if unit:
                config["unit_of_measurement"] = unit
            if state_class:
                config["state_class"] = state_class
            if device_class:
                config["device_class"] = device_class

            topic = f"homeassistant/sensor/{HA_ENTITY_PREFIX}/{key}/config"
            publish(topic, config)

    # Publish one consistent statistics snapshot.
    stats = collect_stats()
    publish(STATE_TOPIC, stats)
    if "--discovery" in sys.argv[1:]:
        print(f"MQTT Discovery: {len(SENSORS)} Sensoren veröffentlicht")
    print("MQTT: FT8-Statistik aktualisiert")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
```
