#!/usr/bin/env python3
"""Build and verify pinned SDRangel dependencies."""

import argparse
import fcntl
import json
import os
import subprocess
import sys
import traceback
from datetime import datetime
from pathlib import Path

from dependency_manifest import (
    load_manifest, inspect_installation, contained_path,
    require, MANIFEST, sha256
)
from dependency_build import (
    build_dependency, verify_installation, MARKER
)


VERSION = "1.0.0"


def state(root, name, dependency):
    directory = root / name
    prefix = directory / "install"

    if directory.is_symlink() or prefix.is_symlink():
        return "INVALID", "Unexpected symbolic link"

    if not prefix.exists():
        return "MISSING", ""

    if not prefix.is_dir():
        return "INVALID", "Installation is not a directory"

    try:
        info = inspect_installation(root, name, dependency)

        if not info["complete"]:
            return "INVALID", ", ".join(info["missing"])

        marker = prefix / MARKER

        if marker.is_symlink():
            return "INVALID", "Unexpected marker symlink"

        if not marker.exists():
            return "UNMANAGED", "No build success marker"

        verify_installation(prefix, name, dependency)
        return "VERIFIED", ""

    except (ValueError, KeyError, TypeError, OSError) as exc:
        return "INVALID", str(exc)


def show_status(root, dependencies):
    counts = {
        "MISSING": 0,
        "UNMANAGED": 0,
        "VERIFIED": 0,
        "INVALID": 0
    }

    print(f"\n{'Dependency':20s} {'Status':13s} Details")
    print("-" * 70)

    for name, dependency in dependencies.items():
        status, detail = state(root, name, dependency)
        counts[status] += 1
        print(f"{name:20s} {status:13s} {detail}")

    print()

    for key, value in counts.items():
        print(f"{key:15s} {value}")

    return counts


def build_plan(root, selected):
    plan = []

    for name, dependency in selected.items():
        status, detail = state(root, name, dependency)

        if status == "VERIFIED":
            action = "SKIP"
        elif status == "MISSING":
            action = "BUILD"
        else:
            action = "BLOCKED"

        print(f"{name:20s} {action:10s} {status} {detail}")
        plan.append((name, dependency, action))

    return plan


def execute_build(root, selected, jobs, dry_run):
    print("\nBuild plan")

    plan = build_plan(root, selected)

    blocked = [name for name, dep, action in plan
               if action == "BLOCKED"]

    require(
        not blocked,
        "Existing installations require review: " + ", ".join(blocked)
    )

    if dry_run:
        print("\nDRY RUN COMPLETE")
        return 0

    for name, dependency, action in plan:
        if action == "SKIP":
            print(f"Verified installation retained: {name}")
            continue

        print(f"\n=== BUILD {name} ===", flush=True)

        build_dependency(
            root,
            name,
            dependency,
            jobs=jobs
        )

    counts = show_status(root, selected)

    require(
        counts["VERIFIED"] == len(selected),
        "Incomplete dependency installation"
    )

    print("\nDEPENDENCY BUILD COMPLETE")
    return 0


def main():
    manifest = load_manifest()
    dependencies = manifest["dependencies"]

    parser = argparse.ArgumentParser(
        description=f"SDRangel Dependency Manager {VERSION}"
    )

    parser.add_argument("--version", action="version",
                        version=VERSION)

    parser.add_argument("--root", type=Path, required=True,
                        help="Dependency root directory")

    parser.add_argument("--jobs", type=int, default=4,
                        help="Parallel build jobs (default: 4)")

    parser.add_argument("--dry-run", action="store_true",
                        help="Show the build plan without changes")

    commands = parser.add_subparsers(
        dest="action", required=True
    )

    commands.add_parser("status", help="Inspect installations")
    commands.add_parser("verify", help="Verify managed installations")
    commands.add_parser("all", help="Build all dependencies")

    one = commands.add_parser("build",
                              help="Build one dependency")
    one.add_argument("name", choices=sorted(dependencies))

    args = parser.parse_args()

    require(1 <= args.jobs <= 256, "Invalid job count")

    root = args.root.expanduser().resolve()

    require(root != Path("/"), "Invalid dependency root")
    require(root != Path.home(), "Invalid dependency root")

    require(
        not any(c in str(root) for c in (";", "@", "\n", "\r")),
        "Unsupported character in dependency root"
    )

    print(f"SDRangel Dependency Manager {VERSION}")
    print("Profile:", manifest["profile"])
    print("Root:", root)
    print("Manifest SHA256:", sha256(MANIFEST))

    if args.action in ("status", "verify"):
        counts = show_status(root, dependencies)

        if args.action == "verify":
            return 0 if counts["VERIFIED"] == len(dependencies) else 1

        return 0

    selected = (
        {args.name: dependencies[args.name]}
        if args.action == "build"
        else dependencies
    )

    if args.dry_run:
        return execute_build(root, selected, args.jobs, True)

    root.mkdir(parents=True, exist_ok=True)

    lockpath = root / ".dependency-manager.lock"

    fd = os.open(
        lockpath,
        os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW,
        0o600
    )

    with os.fdopen(fd, "r+") as lock:
        try:
            fcntl.flock(
                lock, fcntl.LOCK_EX | fcntl.LOCK_NB
            )
        except BlockingIOError:
            raise RuntimeError(
                "Another dependency build is active"
            )

        return execute_build(root, selected, args.jobs, False)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, OSError, KeyError,
            TypeError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("Build interrupted", file=sys.stderr)
        sys.exit(130)
