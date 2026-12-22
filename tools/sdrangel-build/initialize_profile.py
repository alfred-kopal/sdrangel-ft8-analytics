#!/usr/bin/env python3
"""Register the pinned Linux reference profile using a local upstream checkout."""

import argparse
import fcntl
import json
from pathlib import Path
import re

import build_manager as bm

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repo", required=True, type=Path)
parser.add_argument("--cmake-option", action="append", default=[])
parser.add_argument("--runtime-library-dir", action="append", default=[])
parser.add_argument("--strict-plugin-inventory", action="store_true")
parser.add_argument(
    "--profile",
    choices=(bm.DEFAULT, "8.3.0-kubuntu-014"),
    default=bm.DEFAULT,
    help="Select the pinned reference profile"
)
parser.add_argument(
    "--dependencies",
    type=Path,
    help="Root directory of locally installed dependencies"
)
args = parser.parse_args()

home = Path(__file__).resolve().parent
repo = args.repo.resolve(strict=True)

suffix = "" if args.profile == bm.DEFAULT else "-kubuntu"

manifest = json.loads(
    (home / f"reference-profile{suffix}.json").read_text()
)

bm.require(
    manifest["profile"] == args.profile,
    "Reference profile name mismatch"
)

needs_dependencies = any(
    "@DEPENDENCIES@" in option
    for option in manifest["cmake_options"]
)

if needs_dependencies:
    bm.require(
        args.dependencies is not None,
        "This profile requires --dependencies"
    )
    dependencies = args.dependencies.resolve(strict=True)
    bm.require(dependencies.is_dir(), "Invalid dependency directory")
    bm.require(
        not any(c in str(dependencies) for c in (";", "@", "\n", "\r")),
        "Unsupported character in dependency directory"
    )
    manifest["cmake_options"] = [
        option.replace("@DEPENDENCIES@", str(dependencies))
        for option in manifest["cmake_options"]
    ]
else:
    bm.require(
        args.dependencies is None,
        "Selected profile does not use a dependency directory"
    )

commit = manifest["commit"]

bm.require(
    bm.git(repo, "rev-parse", "--verify", commit + "^{commit}") == commit,
    "Pinned upstream commit unavailable"
)

bm.require(
    bm.gitlinks(repo, commit) == manifest["uninitialized_submodules"],
    "Unexpected upstream submodules"
)

options = {
    opt.split("=", 1)[0]: opt
    for opt in manifest["cmake_options"]
}

for opt in args.cmake_option:
    bm.require(
        re.fullmatch(r"-D[A-Za-z_][A-Za-z0-9_]*=.*", opt),
        "Expected -DNAME=VALUE"
    )
    key = opt.split("=", 1)[0]
    bm.require(
        key not in (
            "-DCMAKE_INSTALL_PREFIX",
            "-DCMAKE_HOME_DIRECTORY",
            "-DCMAKE_CACHEFILE_DIR",
            "-DCMAKE_PROJECT_INCLUDE",
            "-DCMAKE_PROJECT_INCLUDE_BEFORE"
        ),
        "Unsupported CMake override"
    )
    options[key] = opt

manifest["cmake_options"] = list(options.values())

manifest["runtime_library_dirs"] = [
    str(Path(p).resolve(strict=True))
    for p in args.runtime_library_dir
]

if args.strict_plugin_inventory:
    manifest["expected_plugins"] = json.loads(
        (home / f"reference-plugins{suffix}.json").read_text()
    )

patchdir = home.parents[1] / "patches/sdrangel-8.3.0"

patches = [
    (patchdir / item["file"], item["sha256"])
    for item in manifest["patches"]
]

with (home / ".manager.lock").open("a") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    bm.register_profile(
        bm.profile_path(args.profile),
        repo, commit, patches, manifest
    )

print("REFERENCE PROFILE REGISTERED")
print("No build or production deployment performed.")
