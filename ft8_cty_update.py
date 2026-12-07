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
