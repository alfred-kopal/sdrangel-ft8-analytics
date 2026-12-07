#!/usr/bin/env python3
"""Independent FT8/FT4 payload interpretation."""

DECODER_VERSION = "0.7.0"

GRID_COUNT = 32400
RR73_GRID = 32373

SPECIAL_FIELDS = {
    32401: ("empty", ""),
    32402: ("acknowledgement", "RRR"),
    32403: ("acknowledgement", "RR73"),
    32404: ("acknowledgement", "73"),
}


def message_type(payload):
    if len(payload) != 77 or set(payload) - {"0", "1"}:
        raise ValueError("Invalid 77-bit payload")

    i3 = int(payload[74:77], 2)
    n3 = int(payload[71:74], 2) if i3 == 0 else None

    return i3, n3


def decode_grid15(value, reply):
    if not 0 <= value < 32768:
        raise ValueError("Invalid 15-bit field")

    if reply not in (0, 1):
        raise ValueError("Invalid reply flag")

    result = {
        "raw_value": value,
        "reply": bool(reply),
        "category": "unknown",
        "locator": None,
        "report_db": None,
        "text": None,
        "ambiguous": False,
    }

    if value == RR73_GRID:
        result.update(
            category="rr73_grid_encoding",
            text="RR73",
            ambiguous=True
        )

    elif value < GRID_COUNT:
        a, remainder = divmod(value, 1800)
        b, remainder = divmod(remainder, 100)
        c, d = divmod(remainder, 10)

        locator = f"{chr(65+a)}{chr(65+b)}{c}{d}"

        result.update(
            category="locator",
            locator=locator,
            text=locator
        )

    elif value in SPECIAL_FIELDS:
        category, text = SPECIAL_FIELDS[value]
        result.update(category=category, text=text)

    elif 32405 <= value <= 32505:
        report = value - 32435

        # Extended negative reports use a wrap offset of 101.
        if report > 50:
            report -= 101

        result.update(
            category="signal_report",
            report_db=report,
            text=("R" if reply else "") + f"{report:+03d}"
        )

    return result



TOKEN_COUNT = 2063592
HASH22_COUNT = 4194304
CALL28_BASE = TOKEN_COUNT + HASH22_COUNT

CALL_CHARSETS = (
    " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    "0123456789",
    " ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    " ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    " ABCDEFGHIJKLMNOPQRSTUVWXYZ",
)

HASH_CHARSET = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ/"


def callsign_hash(callsign, width):
    if width not in (10, 12, 22):
        raise ValueError("Unsupported hash width")

    callsign = callsign.strip().upper()

    if not 1 <= len(callsign) <= 11:
        raise ValueError("Invalid callsign length")

    value = 0

    for character in callsign.ljust(11):
        value = value * 38 + HASH_CHARSET.index(character)

    value = (value * 47055833459) & ((1 << 64) - 1)

    return value >> (64 - width)


def decode_call28(value):
    if not 0 <= value < (1 << 28):
        raise ValueError("Invalid 28-bit callsign field")

    result = {
        "raw_value": value,
        "category": "reserved",
        "callsign": None,
        "text": None,
        "hash_value": None,
        "hash_width": None,
    }

    if value in (0, 1, 2):
        result.update(
            category="token",
            text=("DE", "QRZ", "CQ")[value]
        )

    elif 3 <= value <= 1002:
        result.update(
            category="directed_cq",
            text=f"CQ {value - 3:03d}"
        )

    elif 1003 <= value <= 532443:
        number = value - 1003
        letters = []

        for _ in range(4):
            number, index = divmod(number, 27)
            letters.append(" ABCDEFGHIJKLMNOPQRSTUVWXYZ"[index])

        direction = "".join(reversed(letters)).strip()

        result.update(
            category="directed_cq",
            text=f"CQ {direction}".strip()
        )

    elif TOKEN_COUNT <= value < CALL28_BASE:
        hash_value = value - TOKEN_COUNT

        result.update(
            category="callsign_hash",
            hash_value=hash_value,
            hash_width=22,
            text=f"<HASH22:{hash_value}>"
        )

    elif value >= CALL28_BASE:
        number = value - CALL28_BASE
        characters = []

        for charset in reversed(CALL_CHARSETS):
            number, index = divmod(number, len(charset))
            characters.append(charset[index])

        if number == 0:
            callsign = "".join(reversed(characters)).strip()

            result.update(
                category="standard_callsign",
                callsign=callsign,
                text=callsign
            )

    return result


def selftest_callsigns():
    tests = [
        (0, "token", "DE"),
        (1, "token", "QRZ"),
        (2, "token", "CQ"),
        (3, "directed_cq", "CQ 000"),
        (126, "directed_cq", "CQ 123"),
        (1002, "directed_cq", "CQ 999"),
        (1004, "directed_cq", "CQ A"),
        (532443, "directed_cq", "CQ ZZZZ"),
        (532444, "reserved", None),
        (2063591, "reserved", None),
        (2063592, "callsign_hash", "<HASH22:0>"),
        (6257895, "callsign_hash", "<HASH22:4194303>"),
    ]

    for value, category, text in tests:
        result = decode_call28(value)
        assert result["category"] == category, result
        assert result["text"] == text, result
        print(f"{value:9d} {category:20s} {text} OK")

    for padded in (" K1ABC", "DL1ABC", " G4WJS", " W9XYZ"):
        value = 0

        for character, charset in zip(padded, CALL_CHARSETS):
            value = value * len(charset) + charset.index(character)

        value += CALL28_BASE
        result = decode_call28(value)

        assert result["callsign"] == padded.strip(), result
        print(f"{value:9d} standard_callsign    {result['callsign']} OK")

    for width in (10, 12, 22):
        value = callsign_hash("DL1ABC", width)
        assert 0 <= value < (1 << width)
        print(f"DL1ABC HASH{width}: {value}")

    h22 = callsign_hash("DL1ABC", 22)

    assert h22 >> 10 == callsign_hash("DL1ABC", 12)
    assert h22 >> 12 == callsign_hash("DL1ABC", 10)

    print("All callsign self-tests passed.")



def decode_standard(payload):
    i3, n3 = message_type(payload)

    if i3 not in (1, 2):
        raise ValueError("Not a standard FT8/FT4 message")

    first = decode_call28(int(payload[0:28], 2))
    second = decode_call28(int(payload[29:57], 2))

    suffix1 = bool(int(payload[28]))
    suffix2 = bool(int(payload[57]))

    suffix = "/R" if i3 == 1 else "/P"

    for field, flag in ((first, suffix1), (second, suffix2)):
        field["suffix_flag"] = flag
        field["suffix"] = suffix if flag else ""

        if flag and field["callsign"] is not None:
            field["callsign"] += suffix
            field["text"] += suffix

    grid = decode_grid15(
        int(payload[59:74], 2),
        int(payload[58])
    )

    parts = [
        first["text"] or "<UNKNOWN>",
        second["text"] or "<UNKNOWN>",
    ]

    if grid["text"]:
        if grid["reply"] and grid["category"] == "locator":
            parts.append("R")

        parts.append(grid["text"])

    unknown = (
        first["category"] == "reserved"
        or second["category"] == "reserved"
        or grid["category"] == "unknown"
    )

    unresolved = any(
        field["category"] == "callsign_hash"
        for field in (first, second)
    )

    if unknown:
        status = "partial"
    elif unresolved:
        status = "unresolved_hash"
    elif grid["ambiguous"]:
        status = "ambiguous"
    else:
        status = "decoded"

    return {
        "decoder_version": DECODER_VERSION,
        "i3": i3,
        "n3": n3,
        "message_type": "standard",
        "call1": first,
        "call2": second,
        "grid": grid,
        "locator": grid["locator"],
        "locator_role": "sender" if grid["locator"] else None,
        "message_text": " ".join(parts),
        "decode_status": status,
    }


def selftest_standard():
    tests = [
        (2, 0, 109614115, 0, 0, 0, 1,
         "CQ DL1ABC AA00", "AA00"),

        (10214965, 0, 109614115, 0, 1, 32425, 1,
         "K1ABC DL1ABC R-10", None),

        (10214965, 0, 109614115, 0, 0, 32373, 1,
         "K1ABC DL1ABC RR73", None),

        (10214965, 0, 109614115, 0, 0, 32403, 1,
         "K1ABC DL1ABC RR73", None),

        (10214965, 1, 109614115, 0, 0, 32404, 1,
         "K1ABC/R DL1ABC 73", None),

        (10214965, 0, 109614115, 1, 0, 32404, 2,
         "K1ABC DL1ABC/P 73", None),

        (2063592, 0, 109614115, 0, 0, 32435, 1,
         "<HASH22:0> DL1ABC +00", None),
    ]

    for c1, s1, c2, s2, ir, grid, i3, text, locator in tests:
        payload = (
            f"{c1:028b}{s1:01b}"
            f"{c2:028b}{s2:01b}"
            f"{ir:01b}{grid:015b}{i3:03b}"
        )

        result = decode_standard(payload)

        assert result["message_text"] == text, result
        assert result["locator"] == locator, result

        print(f"{result['message_text']:40s} "
              f"{result['decode_status']:16s} OK")

    print("All standard message self-tests passed.")



def decode_call58(value):
    if not 0 <= value < (1 << 58):
        raise ValueError("Invalid 58-bit callsign field")

    result = {
        "raw_value": value,
        "category": "reserved",
        "callsign": None,
        "text": None,
        "hash_value": None,
        "hash_width": None,
    }

    if value >= 38 ** 11:
        return result

    number = value
    characters = []

    for _ in range(11):
        number, index = divmod(number, 38)
        characters.append(HASH_CHARSET[index])

    callsign = "".join(reversed(characters)).strip()

    if not callsign:
        return result

    result.update(
        category="nonstandard_callsign",
        callsign=callsign,
        text=callsign
    )

    return result


def decode_type4(payload):
    i3, n3 = message_type(payload)

    if i3 != 4:
        raise ValueError("Not a type 4 message")

    hash_value = int(payload[0:12], 2)
    full_call = decode_call58(int(payload[12:70], 2))

    swap = bool(int(payload[70]))
    acknowledgement = int(payload[71:73], 2)
    cq = bool(int(payload[73]))

    hashed_call = {
        "raw_value": hash_value,
        "category": "callsign_hash",
        "callsign": None,
        "text": f"<HASH12:{hash_value}>",
        "hash_value": hash_value,
        "hash_width": 12,
    }

    ack_text = ("", "RRR", "RR73", "73")[acknowledgement]

    if cq:
        first = decode_call28(2)
        second = full_call
        status = "decoded"
    elif swap:
        first = full_call
        second = hashed_call
        status = "unresolved_hash"
    else:
        first = hashed_call
        second = full_call
        status = "unresolved_hash"

    if full_call["callsign"] is None:
        status = "partial"

    parts = [
        first["text"] or "<UNKNOWN>",
        second["text"] or "<UNKNOWN>",
    ]

    if ack_text and not cq:
        parts.append(ack_text)

    return {
        "decoder_version": DECODER_VERSION,
        "i3": i3,
        "n3": n3,
        "message_type": "nonstandard_callsign",
        "call1": first,
        "call2": second,
        "full_call": full_call,
        "raw_hash12": hash_value,
        "swap": swap,
        "cq": cq,
        "acknowledgement": acknowledgement,
        "acknowledgement_text": ack_text,
        "locator": None,
        "locator_role": None,
        "message_text": " ".join(parts),
        "decode_status": status,
    }


def selftest_type4():
    callsign = "DL1ABC/P"
    encoded = 0

    for character in callsign.rjust(11):
        encoded = encoded * 38 + HASH_CHARSET.index(character)

    assert decode_call58(encoded)["callsign"] == callsign
    assert decode_call58(0)["callsign"] is None
    assert decode_call58((1 << 58) - 1)["callsign"] is None

    tests = [
        (0, 0, 1, "CQ DL1ABC/P", "decoded"),
        (0, 0, 0, "<HASH12:594> DL1ABC/P", "unresolved_hash"),
        (1, 0, 0, "DL1ABC/P <HASH12:594>", "unresolved_hash"),
        (0, 1, 0, "<HASH12:594> DL1ABC/P RRR", "unresolved_hash"),
        (0, 2, 0, "<HASH12:594> DL1ABC/P RR73", "unresolved_hash"),
        (1, 3, 0, "DL1ABC/P <HASH12:594> 73", "unresolved_hash"),
    ]

    for swap, ack, cq, text, status in tests:
        payload = (
            f"{594:012b}{encoded:058b}"
            f"{swap:01b}{ack:02b}{cq:01b}{4:03b}"
        )

        result = decode_type4(payload)

        assert result["message_text"] == text, result
        assert result["decode_status"] == status, result
        assert result["locator"] is None, result
        assert result["full_call"]["callsign"] == callsign

        print(f"{text:45s} {status:18s} OK")

    print("All type 4 self-tests passed.")



class CallsignHashIndex:
    """Collision-aware callsign hash index."""

    WIDTHS = (10, 12, 22)

    def __init__(self):
        self.callsigns = set()
        self.index = {}

    def add(self, callsign):
        callsign = callsign.strip().upper()

        if not 3 <= len(callsign) <= 11:
            return False

        if any(c not in HASH_CHARSET for c in callsign):
            return False

        if " " in callsign:
            return False

        if not any(c.isdigit() for c in callsign):
            return False

        if not any(c.isalpha() for c in callsign):
            return False

        if callsign in self.callsigns:
            return False

        self.callsigns.add(callsign)

        for width in self.WIDTHS:
            value = callsign_hash(callsign, width)

            self.index.setdefault(
                (width, value), set()
            ).add(callsign)

        return True

    def add_message(self, message):
        for key in ("call1", "call2"):
            field = message.get(key)

            if not field:
                continue

            if field.get("category") not in (
                "standard_callsign",
                "nonstandard_callsign"
            ):
                continue

            call = field.get("callsign")

            if not call:
                continue

            self.add(call)

            if (
                field.get("category") == "standard_callsign"
                and field.get("suffix_flag")
                and call.endswith(("/R", "/P"))
            ):
                self.add(call[:-2])

    def resolve(self, width, value):
        if width not in self.WIDTHS:
            raise ValueError("Unsupported hash width")

        if not 0 <= value < (1 << width):
            raise ValueError("Invalid hash value")

        candidates = sorted(
            self.index.get((width, value), set())
        )

        if len(candidates) == 1:
            status = "unique_candidate"
        elif len(candidates) > 1:
            status = "collision"
        else:
            status = "unresolved"

        return {
            "hash_width": width,
            "hash_value": value,
            "status": status,
            "candidates": candidates,
            "candidate_count": len(candidates),
            "callsign_candidate": (
                candidates[0]
                if len(candidates) == 1
                else None
            ),
        }


def selftest_hash_index():
    index = CallsignHashIndex()

    for call in (
        "DL90SCHLEI",
        "II2ZME/9",
        "II2ZME/3",
        "IK1MJK/P",
        "MM7JNT",
        "R6BH",
        "UB6OCP",
    ):
        assert index.add(call)

    tests = [
        (22, 3976309, ["DL90SCHLEI"]),
        (22, 3092655, ["II2ZME/9"]),
        (22, 3089132, ["II2ZME/3"]),
        (22, 67268, ["IK1MJK/P"]),
        (12, 1348, ["MM7JNT", "R6BH", "UB6OCP"]),
    ]

    for width, value, expected in tests:
        result = index.resolve(width, value)

        assert result["candidates"] == expected, result

        status = (
            "unique_candidate"
            if len(expected) == 1
            else "collision"
        )

        assert result["status"] == status, result

        print(
            f"HASH{width:02d} {value:8d} "
            f"{status:20s} {', '.join(expected)} OK"
        )

    assert index.resolve(22, 0)["status"] == "unresolved"
    assert not index.add("CQ")
    assert not index.add("QRZ")
    assert not index.add("<HASH22:123>")
    assert not index.add("DL90SCHLEI")
    assert len(index.callsigns) == 7

    print("All hash index self-tests passed.")




FREE_TEXT_CHARSET = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ+-./?"

RU_STATES = (
    "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD "
    "MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC "
    "SD TN TX UT VT VA WA WV WI WY NB NS QC ON MB SK AB BC NWT NF "
    "LB NU YT PEI DC"
).split()

FD_SECTIONS = (
    "AB AK AL AR AZ BC CO CT DE EB EMA ENY EPA EWA GA GTA IA ID "
    "IL IN KS KY LA LAX MAR MB MDC ME MI MN MO MS MT NC ND NE "
    "NFL NH NL NLI NM NNJ NNY NT NTX NV OH OK ONE ONN ONS OR ORG "
    "PAC PR QC RI SB SC SCV SD SDG SF SFL SJV SK SNJ STX SV TN "
    "UT VA VI VT WCF WI WMA WNY WPA WTX WV WWA WY DX"
).split()


def bits_value(payload, start, length):
    return int(payload[start:start + length], 2)


def hash_field(value, width):
    return {
        "raw_value": value,
        "category": "callsign_hash",
        "callsign": None,
        "text": f"<HASH{width}:{value}>",
        "hash_value": value,
        "hash_width": width,
    }


def base_result(payload, name):
    i3, n3 = message_type(payload)

    return {
        "decoder_version": DECODER_VERSION,
        "i3": i3,
        "n3": n3,
        "message_type": name,
        "call1": None,
        "call2": None,
        "locator": None,
        "locator_role": None,
        "message_text": None,
        "decode_status": "decoded",
    }


def radix_text(value, alphabet, length):
    if not 0 <= value < len(alphabet) ** length:
        return None

    characters = []

    for _ in range(length):
        value, index = divmod(value, len(alphabet))
        characters.append(alphabet[index])

    return "".join(reversed(characters))


def field_text(field):
    return field["text"] or "<UNKNOWN>"


def field_status(*fields):
    if any(f["category"] == "reserved" for f in fields):
        return "partial"

    if any(f["category"] == "callsign_hash" for f in fields):
        return "unresolved_hash"

    return "decoded"


def decode_free_text(payload):
    result = base_result(payload, "free_text")
    value = bits_value(payload, 0, 71)

    text = radix_text(value, FREE_TEXT_CHARSET, 13)

    result["free_text_raw"] = value
    result["free_text"] = text

    if text is None:
        result["decode_status"] = "partial"
    else:
        result["message_text"] = text.strip()

    return result


def decode_telemetry(payload):
    result = base_result(payload, "telemetry")
    value = bits_value(payload, 0, 71)

    result["telemetry_raw"] = value
    result["telemetry_hex"] = f"{value:018X}"
    result["message_text"] = result["telemetry_hex"]

    return result


def decode_dxpedition(payload):
    result = base_result(payload, "dxpedition")

    first = decode_call28(bits_value(payload, 0, 28))
    second = decode_call28(bits_value(payload, 28, 28))
    third = hash_field(bits_value(payload, 56, 10), 10)

    report_raw = bits_value(payload, 66, 5)
    report = 2 * report_raw - 30

    text = (
        f"{field_text(first)} RR73; "
        f"{field_text(second)} {field_text(third)} "
        f"{report:+03d}"
    )

    result.update(
        call1=first,
        call2=second,
        call3=third,
        report_raw=report_raw,
        report_db=report,
        message_text=text,
        decode_status=field_status(first, second, third)
    )

    return result


def decode_field_day(payload):
    result = base_result(payload, "arrl_field_day")

    first = decode_call28(bits_value(payload, 0, 28))
    second = decode_call28(bits_value(payload, 28, 28))

    reply = bool(bits_value(payload, 56, 1))
    transmitters = bits_value(payload, 57, 4) + 1

    if result["n3"] == 4:
        transmitters += 16

    station_class = chr(65 + bits_value(payload, 61, 3))
    section_raw = bits_value(payload, 64, 7)

    section = (
        FD_SECTIONS[section_raw - 1]
        if 1 <= section_raw <= len(FD_SECTIONS)
        else None
    )

    parts = [field_text(first), field_text(second)]

    if reply:
        parts.append("R")

    parts.extend([
        f"{transmitters}{station_class}",
        section or f"<SECTION:{section_raw}>",
    ])

    result.update(
        call1=first,
        call2=second,
        reply=reply,
        transmitters=transmitters,
        station_class=station_class,
        section_raw=section_raw,
        section=section,
        message_text=" ".join(parts),
        decode_status=(
            field_status(first, second)
            if section is not None
            else "partial"
        )
    )

    return result


def decode_rtty_roundup(payload):
    result = base_result(payload, "arrl_rtty_roundup")

    tu = bool(bits_value(payload, 0, 1))
    first = decode_call28(bits_value(payload, 1, 28))
    second = decode_call28(bits_value(payload, 29, 28))
    reply = bool(bits_value(payload, 57, 1))
    rst = 529 + 10 * bits_value(payload, 58, 3)
    exchange = bits_value(payload, 61, 13)

    region = None
    serial = None

    if 8001 <= exchange <= 8000 + len(RU_STATES):
        region = RU_STATES[exchange - 8001]
        exchange_text = region

    elif 1 <= exchange <= 8000:
        serial = exchange
        exchange_text = f"{serial:04d}"

    else:
        exchange_text = f"<EXCHANGE:{exchange}>"

    parts = []

    if tu:
        parts.append("TU;")

    parts.extend([field_text(first), field_text(second)])

    if reply:
        parts.append("R")

    parts.extend([str(rst), exchange_text])

    result.update(
        call1=first,
        call2=second,
        thank_you=tu,
        reply=reply,
        rst=rst,
        exchange_raw=exchange,
        region=region,
        serial=serial,
        message_text=" ".join(parts),
        decode_status=(
            field_status(first, second)
            if region is not None or serial is not None
            else "partial"
        )
    )

    return result


def decode_grid25(value):
    if not 0 <= value < 18 * 18 * 10 * 10 * 25 * 25:
        return None

    number = value
    indices = []

    for radix in (25, 25, 10, 10, 18, 18):
        number, index = divmod(number, radix)
        indices.append(index)

    a, b, c, d, e, f = reversed(indices)

    if e >= 24 or f >= 24:
        return None

    return f"{chr(65+a)}{chr(65+b)}{c}{d}{chr(65+e)}{chr(65+f)}"


def decode_eu_vhf(payload):
    result = base_result(payload, "eu_vhf_contest")

    first = hash_field(bits_value(payload, 0, 12), 12)
    second = hash_field(bits_value(payload, 12, 22), 22)

    reply = bool(bits_value(payload, 34, 1))
    rst = 52 + 10 * bits_value(payload, 35, 3)
    serial = bits_value(payload, 38, 11)
    grid_raw = bits_value(payload, 49, 25)

    locator = decode_grid25(grid_raw)

    parts = [field_text(first), field_text(second)]

    if reply:
        parts.append("R")

    parts.extend([
        f"{rst:02d}{serial:04d}",
        locator or f"<GRID25:{grid_raw}>"
    ])

    result.update(
        call1=first,
        call2=second,
        reply=reply,
        rst=rst,
        serial=serial,
        grid_raw=grid_raw,
        locator=locator,
        locator_role="sender" if locator else None,
        message_text=" ".join(parts),
        decode_status=(
            "unresolved_hash" if locator else "partial"
        )
    )

    return result


def selftest_extended_types():
    value = 0

    for character in "HELLO WORLD".ljust(13):
        value = value * 42 + FREE_TEXT_CHARSET.index(character)

    result = decode_payload(f"{value:071b}000000")
    assert result["message_text"] == "HELLO WORLD", result
    print("Type 0.0 free text: OK")

    value = int("7123456789ABCDEF01", 16)

    result = decode_payload(f"{value:071b}101000")
    assert result["telemetry_hex"] == "7123456789ABCDEF01"
    print("Type 0.5 telemetry: OK")

    first = 10214965
    second = 109614115

    payload = (
        f"{first:028b}{second:028b}"
        f"{594:010b}{10:05b}001000"
    )

    result = decode_payload(payload)
    assert result["report_db"] == -10
    assert result["call3"]["hash_value"] == 594
    assert result["message_text"].endswith("-10")
    print("Type 0.1 DXpedition: OK")

    for subtype, transmitters in ((3, 16), (4, 32)):
        payload = (
            f"{first:028b}{second:028b}"
            f"1{15:04b}{0:03b}{11:07b}{subtype:03b}000"
        )

        result = decode_payload(payload)
        assert result["transmitters"] == transmitters
        assert result["section"] == "EMA"
        print(f"Type 0.{subtype} Field Day: OK")

    payload = (
        f"1{first:028b}{second:028b}"
        f"1{5:03b}{8001:013b}011"
    )

    result = decode_payload(payload)
    assert result["rst"] == 579
    assert result["region"] == "AL"
    print("Type 3 RTTY Roundup: OK")

    grid = 0

    for index, radix in zip(
        (8, 14, 9, 1, 13, 15),
        (18, 18, 10, 10, 25, 25)
    ):
        grid = grid * radix + index

    payload = (
        f"{988:012b}{3976309:022b}"
        f"1{4:03b}{3:011b}{grid:025b}101"
    )

    result = decode_payload(payload)

    assert result["locator"] == "IO91NP", result
    assert result["rst"] == 92
    assert result["serial"] == 3
    assert result["reply"]
    assert decode_grid25(24) is None
    assert decode_grid25((1 << 25) - 1) is None

    print("Type 5 EU VHF grid6: OK")
    print("All extended message self-tests passed.")


def decode_payload(payload, hash_index=None):
    """Decode payload and optionally attach hash candidates."""

    i3, n3 = message_type(payload)

    if i3 in (1, 2):
        result = decode_standard(payload)

    elif i3 == 4:
        result = decode_type4(payload)

    elif i3 == 0 and n3 == 0:
        result = decode_free_text(payload)

    elif i3 == 0 and n3 == 1:
        result = decode_dxpedition(payload)

    elif i3 == 0 and n3 in (3, 4):
        result = decode_field_day(payload)

    elif i3 == 0 and n3 == 5:
        result = decode_telemetry(payload)

    elif i3 == 3:
        result = decode_rtty_roundup(payload)

    elif i3 == 5:
        result = decode_eu_vhf(payload)

    else:
        return {
            "decoder_version": DECODER_VERSION,
            "i3": i3,
            "n3": n3,
            "message_type": "unsupported",
            "call1": None,
            "call2": None,
            "locator": None,
            "locator_role": None,
            "message_text": None,
            "decode_status": "unsupported",
        }

    resolutions = []

    for key in ("call1", "call2", "call3"):
        field = result.get(key)

        if not field or field["category"] != "callsign_hash":
            continue

        width = field["hash_width"]
        value = field["hash_value"]

        if hash_index is not None:
            resolution = hash_index.resolve(width, value)
        else:
            resolution = {
                "hash_width": width,
                "hash_value": value,
                "status": "unresolved",
                "candidates": [],
                "candidate_count": 0,
                "callsign_candidate": None,
            }

        field["hash_resolution"] = resolution
        resolutions.append(resolution["status"])

    result["hash_resolution_statuses"] = resolutions

    if result["decode_status"] == "partial":
        return result

    if "collision" in resolutions:
        result["decode_status"] = "hash_collision"

    elif "unresolved" in resolutions:
        result["decode_status"] = "unresolved_hash"

    elif resolutions:
        result["decode_status"] = "hash_candidate"

    return result


def selftest_dispatcher():
    index = CallsignHashIndex()

    for call in (
        "DL90SCHLEI",
        "MM7JNT",
        "R6BH",
        "UB6OCP",
    ):
        index.add(call)

    value = TOKEN_COUNT + 3976309

    payload = (
        f"{value:028b}0"
        f"{109614115:028b}0"
        f"0{32403:015b}{1:03b}"
    )

    result = decode_payload(payload, index)

    assert result["decode_status"] == "hash_candidate"
    assert result["call1"]["hash_value"] == 3976309
    assert result["call1"]["callsign"] is None
    assert (
        result["call1"]["hash_resolution"]["callsign_candidate"]
        == "DL90SCHLEI"
    )

    print("HASH22 candidate preserved: OK")

    encoded = 0

    for character in "DL90SCHLEI".rjust(11):
        encoded = encoded * 38 + HASH_CHARSET.index(character)

    payload = (
        f"{1348:012b}{encoded:058b}"
        f"0{2:02b}0{4:03b}"
    )

    result = decode_payload(payload, index)

    assert result["decode_status"] == "hash_collision"
    assert result["call1"]["hash_resolution"]["candidate_count"] == 3
    assert result["call1"]["callsign"] is None

    print("HASH12 collision preserved: OK")

    result = decode_payload(payload)

    assert result["decode_status"] == "unresolved_hash"

    print("Missing hash index handled: OK")

    result = decode_payload("0" * 71 + "111000")

    assert result["decode_status"] == "unsupported"
    assert result["i3"] == 0
    assert result["n3"] == 7

    print("Unsupported message preserved: OK")
    print("All payload dispatcher self-tests passed.")


def selftest():
    tests = [
        (0,     0, "locator", "AA00"),
        (32399, 0, "locator", "RR99"),
        (32373, 0, "rr73_grid_encoding", "RR73"),
        (32400, 0, "unknown", None),
        (32401, 0, "empty", ""),
        (32402, 0, "acknowledgement", "RRR"),
        (32403, 0, "acknowledgement", "RR73"),
        (32404, 0, "acknowledgement", "73"),
        (32409, 1, "signal_report", "R-26"),
        (32435, 0, "signal_report", "+00"),
        (32463, 1, "signal_report", "R+28"),
        (32484, 0, "signal_report", "+49"),
        (32485, 0, "signal_report", "+50"),
        (32486, 0, "signal_report", "-50"),
        (32486, 1, "signal_report", "R-50"),
        (32505, 0, "signal_report", "-31"),
        (32505, 1, "signal_report", "R-31"),
        (32506, 0, "unknown", None),
        (32767, 0, "unknown", None),
    ]

    for value, reply, category, text in tests:
        result = decode_grid15(value, reply)
        assert result["category"] == category, result
        assert result["text"] == text, result

        if category != "locator":
            assert result["locator"] is None, result

        print(f"{value:5d} IR={reply} {category:22s} {text} OK")

    assert decode_grid15(32373, 0)["ambiguous"]
    assert message_type("0" * 74 + "001") == (1, None)
    assert message_type("0" * 74 + "010") == (2, None)
    assert message_type("0" * 71 + "001000") == (0, 1)

    print("\nAll decoder self-tests passed.")


if __name__ == "__main__":
    selftest()
    selftest_callsigns()
    selftest_standard()
    selftest_type4()
    selftest_hash_index()
    selftest_dispatcher()
    selftest_extended_types()
