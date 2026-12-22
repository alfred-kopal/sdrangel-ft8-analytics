"""Validate the SDRangel dependency manifest and inspect installations."""

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

HOME = Path(__file__).resolve().parent
MANIFEST = HOME / "manifest-kubuntu.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_hash(value, length):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[0-9a-f]{%d}" % length, value),
        f"Invalid {length}-character digest"
    )


def relative_path(value):
    require(isinstance(value, str) and value, "Empty path")
    path = Path(value)
    require(
        not path.is_absolute()
        and ".." not in path.parts
        and "\x00" not in value,
        f"Unsafe relative path: {value}"
    )
    return path


def contained_path(root, value):
    root = Path(root).resolve()
    path = (root / relative_path(value)).resolve()
    require(path.is_relative_to(root), f"Path escapes root: {value}")
    return path


def validate_repository(url):
    require(
        isinstance(url, str)
        and re.fullmatch(
            r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\.git",
            url
        ),
        f"Invalid repository URL: {url}"
    )


def load_manifest(path=MANIFEST):
    path = Path(path).resolve()
    data = json.loads(path.read_text(encoding="utf-8"))

    require(data["format"] == 1, "Unsupported manifest format")
    require(data["profile"] == "8.3.0-kubuntu-014",
            "Unexpected reference profile")

    deps = data["dependencies"]
    require(isinstance(deps, dict) and deps, "Empty dependencies")

    for name, dep in deps.items():
        require(re.fullmatch(r"[a-z0-9_-]+", name),
                f"Invalid dependency name: {name}")

        validate_repository(dep["repository"])
        validate_hash(dep["commit"], 40)

        require(dep["build_system"] in ("cmake", "autotools"),
                f"Unsupported build system: {name}")

        require(dep["artifacts"], f"No artifacts: {name}")

        for artifact in dep["artifacts"]:
            relative_path(artifact)

        for sub in dep["submodules"]:
            relative_path(sub["path"])
            validate_repository(sub["repository"])
            validate_hash(sub["commit"], 40)

        for patch in dep["patches"]:
            relative_path(patch["apply_at"])
            validate_hash(patch["original_tree"], 40)
            validate_hash(patch["patched_tree"], 40)
            validate_hash(patch["sha256"], 64)

            file = contained_path(path.parent, patch["file"])

            require(file.is_file(), f"Missing patch: {file}")
            require(sha256(file) == patch["sha256"],
                    f"Patch checksum mismatch: {file}")

        if "model" in dep:
            model = dep["model"]
            url = urlsplit(model["url"])

            require(url.scheme == "https"
                    and url.netloc == "media.xiph.org",
                    "Unexpected model download source")

            relative_path(model["filename"])
            require(Path(model["filename"]).name == model["filename"],
                    "Invalid model filename")
            validate_hash(model["sha256"], 64)

        if dep["build_system"] == "cmake":
            require(dep["generator"] == "Ninja",
                    f"Unexpected generator: {name}")

            for key, value in dep["cmake_options"].items():
                require(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key),
                        f"Invalid CMake option: {key}")
                require(isinstance(value, str),
                        f"Invalid CMake value: {key}")
                require(key not in (
                    "CMAKE_INSTALL_PREFIX",
                    "CMAKE_HOME_DIRECTORY",
                    "CMAKE_CACHEFILE_DIR",
                    "CMAKE_PROJECT_INCLUDE",
                    "CMAKE_PROJECT_INCLUDE_BEFORE"
                ), f"Reserved CMake option: {key}")

    return data


def inspect_installation(root, name, dependency):
    root = Path(root).resolve()
    prefix = contained_path(root, f"{name}/install")
    missing = []

    for artifact in dependency["artifacts"]:
        path = contained_path(prefix, artifact)

        if not path.is_file() or path.stat().st_size == 0:
            missing.append(artifact)

    return {
        "name": name,
        "prefix": str(prefix),
        "complete": not missing,
        "expected": len(dependency["artifacts"]),
        "missing": missing
    }
