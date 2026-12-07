#!/usr/bin/env python3

"""CRC-14 validation for FT8/FT4 raw telegrams."""

POLYNOMIAL = 0x6757
CRC_MASK = 0x3FFF


def crc14(payload: str) -> int:
    """Calculate CRC-14 over 77 payload bits plus five zero bits."""

    if len(payload) != 77 or set(payload) - {"0", "1"}:
        raise ValueError("Invalid 77-bit payload")

    value = int(payload, 2) << 19

    while value.bit_length() > 14:
        shift = value.bit_length() - 15
        value ^= POLYNOMIAL << shift

    return value & CRC_MASK


def validate_crc(
    bits: str,
    mode: str
) -> tuple[int, int | None, bool | None]:
    """Return received CRC, calculated CRC and validation status."""

    expected = {"FT8": 174, "FT4": 91}.get(mode)

    if expected is None:
        raise ValueError(f"Unsupported mode: {mode}")

    if len(bits) != expected or set(bits) - {"0", "1"}:
        raise ValueError("Invalid codeword")

    received = int(bits[77:91], 2)

    if mode == "FT4":
        # FT4 CRC validation requires payload remasking.
        # Until implemented, validation status remains unknown.
        return received, None, None

    calculated = crc14(bits[:77])

    return received, calculated, received == calculated


def selftest():
    bits = (
        "000000000000000000000000001001000000110000000101010111"
        "011001000100101100100010110010001001001100010011011"
        "111111000010111111110111000100001000001000000000010"
        "000011000010110011"
    )

    received, calculated, valid = validate_crc(bits, "FT8")

    assert valid is True
    assert received == calculated

    corrupted = ("1" if bits[0] == "0" else "0") + bits[1:]
    assert validate_crc(corrupted, "FT8")[2] is False

    assert crc14("0" * 77) == 0

    print(f"CRC received:   0x{received:04X}")
    print(f"CRC calculated: 0x{calculated:04X}")
    print("Original telegram: OK")
    print("Corrupted telegram detection: OK")
    print("Zero payload calculation: OK")
    print("CRC selftest: OK")


if __name__ == "__main__":
    selftest()
