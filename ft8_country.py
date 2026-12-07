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
