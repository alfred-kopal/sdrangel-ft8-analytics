"""Fetch and verify the pinned RNNoise model archive."""

import os
import shutil
import tarfile
import tempfile
from pathlib import Path
from urllib.request import urlopen

from dependency_manifest import require, sha256, contained_path


EXPECTED_FILES = {
    "models/rnnoise8Za_25.pth",
    "src/rnnoise_data.c",
    "src/rnnoise_data.h",
    "src/rnnoise_data_little.c",
    "src/rnnoise_data_little.h",
}


def verify_archive(archive, model):
    archive = Path(archive)

    require(archive.is_file(), "Missing RNNoise model archive")
    require(
        sha256(archive) == model["sha256"],
        "RNNoise model checksum mismatch"
    )

    with tarfile.open(archive, "r:gz") as tar:
        members = tar.getmembers()
        names = [m.name for m in members]

        require(
            len(names) == len(EXPECTED_FILES)
            and set(names) == EXPECTED_FILES,
            "Unexpected RNNoise archive contents"
        )

        for member in members:
            require(member.isfile(), "Non-regular archive member")
            require(member.size > 0, "Empty model file")

    return archive


def acquire_model(model, cache, local=None):
    """Populate a verified cache without overwriting existing files."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)

    target = contained_path(cache, model["filename"])

    if target.exists():
        return verify_archive(target, model)

    fd, tempname = tempfile.mkstemp(
        prefix=".rnnoise-", dir=cache
    )

    temp = Path(tempname)

    try:
        with os.fdopen(fd, "wb") as output:
            if local is not None:
                with Path(local).open("rb") as source:
                    shutil.copyfileobj(source, output)
            else:
                print("Downloading verified RNNoise model", flush=True)

                with urlopen(model["url"], timeout=120) as source:
                    require(
                        source.geturl().startswith("https://"),
                        "Insecure model download redirect"
                    )
                    shutil.copyfileobj(source, output)

        verify_archive(temp, model)
        os.link(temp, target)

    finally:
        temp.unlink(missing_ok=True)

    return verify_archive(target, model)


def prepare_model(source, dependency, cache, local=None):
    """Install verified model files into a fresh source checkout."""
    source = Path(source).resolve()
    model = dependency["model"]

    version = (source / "model_version").read_text().strip()

    require(
        version == model["version"],
        "RNNoise model version mismatch"
    )

    require(
        model["filename"] == f"rnnoise_data-{version}.tar.gz",
        "RNNoise model filename mismatch"
    )

    archive = acquire_model(model, cache, local)

    print(f"Model version: {version}", flush=True)
    print("RNNoise archive SHA256: PASS", flush=True)

    targets = {}

    for name in sorted(EXPECTED_FILES):
        target = contained_path(source, name)
        require(
            not target.exists() and not target.is_symlink(),
            f"Model file already exists: {name}"
        )
        targets[name] = target

    created = []

    try:
        with tarfile.open(archive, "r:gz") as tar:
            for name, target in targets.items():
                target.parent.mkdir(parents=True, exist_ok=True)

                member = tar.getmember(name)
                stream = tar.extractfile(member)

                require(stream is not None, f"Cannot read {name}")

                with stream, target.open("xb") as output:
                    created.append(target)
                    shutil.copyfileobj(stream, output)

                require(
                    target.stat().st_size == member.size,
                    f"Model extraction failed: {name}"
                )

                print(f"Extracted {name}: PASS", flush=True)

    except BaseException:
        for target in created:
            target.unlink(missing_ok=True)
        raise

    return archive
