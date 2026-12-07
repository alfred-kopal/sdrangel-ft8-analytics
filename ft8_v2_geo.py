#!/usr/bin/env python3
"""Maidenhead locator geometry for FT8 Analytics V2."""

import re
import math

GEO_VERSION = "0.3.0"

LOCATOR_PATTERN = re.compile(
    r"[A-R]{2}[0-9]{2}(?:[A-X]{2})?"
)


def decode_locator(locator):
    locator = locator.strip().upper()

    if not LOCATOR_PATTERN.fullmatch(locator):
        raise ValueError(f"Invalid Maidenhead locator: {locator}")

    west = -180.0 + (ord(locator[0]) - 65) * 20
    south = -90.0 + (ord(locator[1]) - 65) * 10

    west += int(locator[2]) * 2
    south += int(locator[3])

    width = 2.0
    height = 1.0

    if len(locator) == 6:
        width /= 24
        height /= 24

        west += (ord(locator[4]) - 65) * width
        south += (ord(locator[5]) - 65) * height

    east = west + width
    north = south + height

    longitude = west + width / 2
    latitude = south + height / 2

    return {
        "geo_version": GEO_VERSION,
        "locator": locator,
        "precision": len(locator),
        "latitude": latitude,
        "longitude": longitude,
        "north": north,
        "south": south,
        "east": east,
        "west": west,
        "width_degrees": width,
        "height_degrees": height,
    }



EARTH_RADIUS_KM = 6371.0088


def distance_bearing(lat1, lon1, lat2, lon2):
    for lat, lon in ((lat1, lon1), (lat2, lon2)):
        if not math.isfinite(lat) or not math.isfinite(lon):
            raise ValueError("Non-finite coordinates")

        if not -90 <= lat <= 90 or not -180 <= lon <= 180:
            raise ValueError("Coordinates out of range")

    phi1, phi2 = map(math.radians, (lat1, lat2))
    delta_phi = phi2 - phi1
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2)
        * math.sin(delta_lon / 2) ** 2
    )

    a = max(0.0, min(1.0, a))

    central_angle = 2 * math.atan2(
        math.sqrt(a), math.sqrt(1 - a)
    )

    distance = EARTH_RADIUS_KM * central_angle

    y = math.sin(delta_lon) * math.cos(phi2)

    x = (
        math.cos(phi1) * math.sin(phi2)
        - math.sin(phi1) * math.cos(phi2)
        * math.cos(delta_lon)
    )

    if math.hypot(x, y) < 1e-12 or abs(lat1) == 90:
        bearing = None
    else:
        bearing = math.degrees(math.atan2(y, x)) % 360

    return {
        "distance_km": distance,
        "bearing_deg": bearing,
    }


def selftest_distance():
    quarter = math.pi * EARTH_RADIUS_KM / 2

    tests = [
        (0, 0, 0, 0, 0, None),
        (0, 0, 0, 90, quarter, 90),
        (0, 0, 0, -90, quarter, 270),
        (0, 0, 90, 0, quarter, 0),
        (0, 0, -90, 0, quarter, 180),
        (0, 0, 0, 180, quarter * 2, None),
        (0, 179, 0, -179,
         EARTH_RADIUS_KM * math.radians(2), 90),
    ]

    for lat1, lon1, lat2, lon2, distance, bearing in tests:
        result = distance_bearing(lat1, lon1, lat2, lon2)

        assert math.isclose(
            result["distance_km"], distance, abs_tol=1e-6
        ), result

        if bearing is None:
            assert result["bearing_deg"] is None
        else:
            assert math.isclose(
                result["bearing_deg"], bearing, abs_tol=1e-9
            ), result

        print(
            f"({lat1:3d},{lon1:4d}) -> "
            f"({lat2:3d},{lon2:4d}) "
            f"{result['distance_km']:12.3f} km "
            f"Azimut={result['bearing_deg']} OK"
        )

    print("All distance and bearing self-tests passed.")



def locator_distance_bounds(latitude, longitude, locator):
    geo = decode_locator(locator)

    center = distance_bearing(
        latitude, longitude,
        geo["latitude"], geo["longitude"]
    )

    south = math.radians(geo["south"])
    north = math.radians(geo["north"])
    west = math.radians(geo["west"])
    east = math.radians(geo["east"])

    phi = math.radians(latitude)
    lam = math.radians(longitude)

    longitudes = {west, east}

    for shift in range(-2, 3):
        for offset in (0, math.pi):
            candidate = lam + offset + shift * 2 * math.pi

            if west <= candidate <= east:
                longitudes.add(candidate)

    distances = []

    for lon in longitudes:
        latitudes = {south, north}

        a = math.sin(phi)
        b = math.cos(phi) * math.cos(lon - lam)

        stationary = math.atan2(a, b)

        for shift in range(-2, 3):
            candidate = stationary + shift * math.pi

            if south <= candidate <= north:
                latitudes.add(candidate)

        for lat in latitudes:
            position = distance_bearing(
                latitude, longitude,
                math.degrees(lat),
                math.degrees(lon)
            )

            distances.append(position["distance_km"])

    return {
        "locator": geo["locator"],
        "center_distance_km": center["distance_km"],
        "min_distance_km": min(distances),
        "max_distance_km": max(distances),
        "bearing_deg": center["bearing_deg"],
    }


def selftest_bounds():
    tests = [
        (0, 0, "JJ00"),
        (0, 180, "AA00"),
        (51.40574, 7.16228, "JO31"),
        (51.40574, 7.16228, "MN72"),
        (51.40574, 7.16228, "MO74"),
        (51.40574, 7.16228, "IO91NP"),
        (90, 0, "RR99"),
        (-90, 0, "AA00"),
    ]

    for latitude, longitude, locator in tests:
        result = locator_distance_bounds(
            latitude, longitude, locator
        )

        minimum = result["min_distance_km"]
        maximum = result["max_distance_km"]
        center = result["center_distance_km"]

        assert minimum <= center + 1e-6
        assert center <= maximum + 1e-6

        geo = decode_locator(locator)

        for i in range(21):
            lat = geo["south"] + geo["height_degrees"] * i / 20

            for j in range(21):
                lon = geo["west"] + geo["width_degrees"] * j / 20

                distance = distance_bearing(
                    latitude, longitude, lat, lon
                )["distance_km"]

                assert minimum - 1e-6 <= distance
                assert distance <= maximum + 1e-6

        print(
            f"{locator:8s} "
            f"Min={minimum:10.3f} "
            f"Center={center:10.3f} "
            f"Max={maximum:10.3f} km OK"
        )

    assert locator_distance_bounds(
        51.40574, 7.16228, "JO31"
    )["min_distance_km"] < 1e-6

    assert math.isclose(
        locator_distance_bounds(
            0, 180, "JJ00"
        )["max_distance_km"],
        math.pi * EARTH_RADIUS_KM,
        abs_tol=1e-6
    )

    print("All geographic distance bounds tests passed.")


def selftest():
    tests = [
        ("AA00", -89.5, -179.0),
        ("RR99", 89.5, 179.0),
        ("JJ00", 0.5, 1.0),
        ("JO30", 50.5, 7.0),
        ("JN86", 46.5, 17.0),
        ("JN36", 46.5, 7.0),
        ("IO91NP", 51.6458333333333, -0.875),
        ("AA00AA", -89.9791666666667, -179.958333333333),
        ("RR99XX", 89.9791666666667, 179.958333333333),
    ]

    for locator, latitude, longitude in tests:
        result = decode_locator(locator)

        assert math.isclose(
            result["latitude"], latitude, abs_tol=1e-9
        ), result

        assert math.isclose(
            result["longitude"], longitude, abs_tol=1e-9
        ), result

        assert -90 <= result["south"] < result["north"] <= 90
        assert -180 <= result["west"] < result["east"] <= 180

        print(
            f"{locator:8s} "
            f"Lat={result['latitude']:12.8f} "
            f"Lon={result['longitude']:13.8f} OK"
        )

    for locator in (
        "", "JO3", "JO300", "SS00",
        "JO30YY", "JO30ZZ", "RR73XY",
        "PA12ABCD", "1234", "JO3A"
    ):
        try:
            decode_locator(locator)
        except ValueError:
            print(f"{locator!r:12s} rejected: OK")
        else:
            raise AssertionError(
                f"Invalid locator accepted: {locator}"
            )

    assert decode_locator("jo30") == decode_locator("JO30")

    print("Case normalization: OK")
    print("All geographic self-tests passed.")


if __name__ == "__main__":
    selftest()
    selftest_distance()
    selftest_bounds()
