#!/usr/bin/env python3
"""Exclusive publisher lock for FT8 Analytics V2."""

import fcntl
import os
import subprocess
import sys
import tempfile

from contextlib import contextmanager
from pathlib import Path

from ft8_config import ROOT

LOCK_FILE = ROOT / ".ft8_v2_publish.lock"


class PublisherBusy(RuntimeError):
    pass


@contextmanager
def publisher_lock(path=LOCK_FILE):
    with open(path, "a+") as handle:
        try:
            fcntl.flock(
                handle.fileno(),
                fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError as exc:
            raise PublisherBusy(
                "Another V2 publisher is active"
            ) from exc

        try:
            handle.seek(0)
            handle.truncate()
            handle.write(f"{os.getpid()}\n")
            handle.flush()

            yield

        finally:
            fcntl.flock(
                handle.fileno(),
                fcntl.LOCK_UN
            )


def selftest():
    with tempfile.TemporaryDirectory(
        prefix="ft8-v2-lock-test-"
    ) as directory:

        path = Path(directory) / "publisher.lock"

        command = [
            sys.executable,
            str(Path(__file__).resolve()),
            "--probe",
            str(path),
        ]

        with publisher_lock(path):
            print("Exclusive lock acquisition: OK")

            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=10,
            )

            assert result.returncode == 75
            print("Parallel process rejected: OK")

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=10,
        )

        assert result.returncode == 0
        print("Lock release and reacquisition: OK")

        try:
            with publisher_lock(path):
                raise ValueError("Simulated failure")
        except ValueError:
            pass

        with publisher_lock(path):
            print("Lock release after exception: OK")

    print("All publisher lock tests passed.")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--probe":
        try:
            with publisher_lock(Path(sys.argv[2])):
                pass
        except PublisherBusy:
            raise SystemExit(75)
    else:
        selftest()
