"""Build pinned dependencies using isolated staging directories."""

import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from dependency_manifest import (
    MANIFEST, contained_path, require, sha256
)
from dependency_source import prepare_source
from dependency_model import prepare_model


MARKER = ".dependency-success.json"


def clean_environment():
    env = os.environ.copy()

    for key in (
        "LD_LIBRARY_PATH", "LD_PRELOAD", "DESTDIR",
        "CMAKE_PREFIX_PATH", "CMAKE_GENERATOR",
        "CMAKE_TOOLCHAIN_FILE", "PKG_CONFIG_PATH",
        "CFLAGS", "CXXFLAGS", "CPPFLAGS", "LDFLAGS",
        "MAKEFLAGS", "QTDIR"
    ):
        env.pop(key, None)

    env["LC_ALL"] = "C"
    return env


def run(args, cwd, env):
    command = [str(x) for x in args]

    print("RUN", " ".join(command), flush=True)

    subprocess.run(
        command,
        cwd=cwd,
        env=env,
        check=True
    )


def artifact_hashes(prefix, dependency):
    result = {}

    for name in dependency["artifacts"]:
        path = contained_path(prefix, name)

        require(
            path.is_file() and path.stat().st_size > 0,
            f"Missing or empty artifact: {name}"
        )

        result[name] = sha256(path)

    return result


def verify_installation(prefix, name, dependency):
    prefix = Path(prefix).resolve()
    marker = prefix / MARKER

    require(marker.is_file() and not marker.is_symlink(),
            "Missing build success marker")

    record = json.loads(marker.read_text(encoding="utf-8"))

    require(record["format"] == 1, "Invalid marker format")
    require(record["name"] == name, "Dependency name mismatch")
    require(record["commit"] == dependency["commit"],
            "Dependency revision mismatch")
    require(record["manifest_sha256"] == sha256(MANIFEST),
            "Dependency manifest changed")
    require(record["artifacts"] == artifact_hashes(prefix, dependency),
            "Installed artifact checksum mismatch")

    return record


def build_dependency(root, name, dependency, jobs=4,
                     local=None, model_archive=None):
    """Build into a fresh prefix and retain existing installations."""
    require(isinstance(jobs, int) and 1 <= jobs <= 256,
            "Invalid parallel job count")

    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)

    directory = contained_path(root, name)
    require(directory == root / name, "Unexpected dependency path")
    directory.mkdir(exist_ok=True)

    prefix = directory / "install"

    require(
        not prefix.exists() and not prefix.is_symlink(),
        f"Installation already exists: {prefix}"
    )

    env = clean_environment()

    priority = ["nice", "-n", "10", "ionice", "-c", "3"]

    with tempfile.TemporaryDirectory(
        prefix=".build-", dir=directory
    ) as temporary:

        work = Path(temporary)
        source = work / "source"
        build = work / "build"
        staging = work / "staging"

        build.mkdir()
        staging.mkdir()

        prepare_source(dependency, source, local=local)

        if "model" in dependency:
            prepare_model(
                source, dependency, root / ".model-cache",
                local=model_archive
            )

        install_env = env.copy()
        install_env["DESTDIR"] = str(staging)

        if dependency["build_system"] == "cmake":
            options = [
                f"-D{k}={v}"
                for k, v in dependency["cmake_options"].items()
            ]

            run([
                "cmake", "-S", source, "-B", build,
                "-G", dependency["generator"],
                *options,
                f"-DCMAKE_INSTALL_PREFIX={prefix}"
            ], work, env)

            for target in dependency.get("prebuild_targets", []):
                run([
                    *priority, "cmake", "--build", build,
                    "--target", target, "--parallel", jobs
                ], work, env)

            run([
                *priority, "cmake", "--build", build,
                "--parallel", jobs
            ], work, env)

            run([
                "cmake", "--install", build,
                "--prefix", prefix
            ], work, install_env)

        elif dependency["build_system"] == "autotools":
            run(["autoreconf", "-isf"], source, env)

            run([
                source / "configure",
                f"--prefix={prefix}",
                f"--libdir={prefix}/lib",
                *dependency["configure_options"]
            ], build, env)

            run([*priority, "make", f"-j{jobs}"], build, env)
            run(["make", "install"], build, install_env)

        else:
            raise ValueError("Unsupported build system")

        payload = staging / prefix.relative_to("/")

        require(payload.is_dir() and not payload.is_symlink(),
                "Missing staged installation")

        for item in staging.rglob("*"):
            if item.is_file() or item.is_symlink():
                require(item.is_relative_to(payload),
                        f"Unexpected staged file: {item}")
                require(item.resolve().is_relative_to(payload),
                        f"External staged symlink: {item}")

        hashes = artifact_hashes(payload, dependency)

        record = {
            "format": 1,
            "name": name,
            "commit": dependency["commit"],
            "manifest_sha256": sha256(MANIFEST),
            "completed_utc": datetime.now(timezone.utc).isoformat(),
            "artifacts": hashes
        }

        marker = payload / MARKER

        with marker.open("x", encoding="utf-8") as stream:
            json.dump(record, stream, indent=2, sort_keys=True)
            stream.write("\n")

        require(not prefix.exists() and not prefix.is_symlink(),
                "Installation appeared during build")

        os.rename(payload, prefix)

        verify_installation(prefix, name, dependency)

    print(f"BUILD COMPLETE: {name}", flush=True)

    return prefix
