#!/usr/bin/env python3
"""Central publication scheduler for FT8 Analytics V2."""

import argparse
import logging
import math
import time

from ft8_config import CONFIG
from ft8_v2_publish_controller import run
from ft8_v2_lock import PublisherBusy

SCHEDULER_VERSION = "0.1.0"
CFG = CONFIG["mqtt_v2"]

LOG = logging.getLogger("ft8-v2-scheduler")


def get_intervals():
    intervals = {
        kind: float(CFG[f"{kind}_interval_seconds"])
        for kind in ("summary", "distribution", "map")
    }

    for kind, interval in intervals.items():
        if not math.isfinite(interval) or interval < 1:
            raise ValueError(f"Invalid interval: {kind}")

    return intervals


def due_kinds(deadlines, now):
    return tuple(
        kind for kind, deadline in deadlines.items()
        if deadline <= now
    )


def advance(deadlines, intervals, kinds, now):
    for kind in kinds:
        deadline = deadlines[kind]
        interval = intervals[kind]

        if deadline <= now:
            steps = math.floor(
                (now - deadline) / interval
            ) + 1

            deadlines[kind] = deadline + steps * interval


def scheduler():
    if not CFG["enabled"]:
        raise SystemExit("MQTT V2 publishing disabled.")

    intervals = get_intervals()
    now = time.monotonic()

    deadlines = {
        kind: now for kind in intervals
    }

    LOG.info("Scheduler version: %s", SCHEDULER_VERSION)
    LOG.info("Publication intervals: %s", intervals)

    while True:
        now = time.monotonic()
        kinds = due_kinds(deadlines, now)

        if not kinds:
            delay = min(deadlines.values()) - now
            time.sleep(max(0.01, delay))
            continue

        LOG.info("Publication due: %s", ", ".join(kinds))

        try:
            run(kinds, publish=True)

        except PublisherBusy:
            LOG.warning("Publisher busy; retry in 2 seconds")
            time.sleep(2)
            continue

        except Exception:
            LOG.exception("Publication failed")
            raise

        advance(
            deadlines,
            intervals,
            kinds,
            time.monotonic(),
        )


def selftest():
    intervals = {
        "summary": 15,
        "distribution": 60,
        "map": 60,
    }

    deadlines = {
        kind: 0.0 for kind in intervals
    }

    expected = {
        0: ("summary", "distribution", "map"),
        15: ("summary",),
        30: ("summary",),
        45: ("summary",),
        60: ("summary", "distribution", "map"),
        75: ("summary",),
        90: ("summary",),
        105: ("summary",),
        120: ("summary", "distribution", "map"),
    }

    for now in range(121):
        kinds = due_kinds(deadlines, now)

        assert kinds == expected.get(now, ()), (
            now, kinds
        )

        if kinds:
            print(
                f"T+{now:3d}s: {', '.join(kinds)}"
            )

            advance(
                deadlines, intervals, kinds, now
            )

    print("Combined publication scheduling: OK")
    print("Monotonic interval alignment: OK")

    deadlines = {
        kind: 0.0 for kind in intervals
    }

    kinds = due_kinds(deadlines, 137)

    advance(
        deadlines, intervals, kinds, 137
    )

    assert deadlines == {
        "summary": 150.0,
        "distribution": 180.0,
        "map": 180.0,
    }

    print("Missed interval handling: OK")
    print("No catch-up publication storm: OK")
    print("Configured intervals:", get_intervals())
    print("All scheduler self-tests passed.")


def main():
    parser = argparse.ArgumentParser()

    modes = parser.add_mutually_exclusive_group(
        required=True
    )

    modes.add_argument(
        "--selftest", action="store_true"
    )

    modes.add_argument(
        "--run", action="store_true"
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s %(message)s",
    )

    if args.selftest:
        selftest()
    else:
        scheduler()


if __name__ == "__main__":
    main()
