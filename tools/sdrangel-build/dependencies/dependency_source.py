"""Fetch pinned dependency sources and verify local patches."""

import os
from pathlib import Path
import subprocess

from dependency_manifest import (
    HOME, contained_path, require, sha256, validate_hash,
    validate_repository
)


def git(directory, *args):
    """Run Git without interactive credential prompts."""
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"

    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE",
                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        env.pop(key, None)

    command = ["git", "-C", str(directory), *map(str, args)]

    result = subprocess.run(
        command,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )

    if result.returncode:
        raise RuntimeError(
            f"Git operation failed in {directory}\n"
            f"{result.stderr.strip()}"
        )

    return result.stdout.strip()


def checkout(repository, commit, destination, local=None):
    """Create a new checkout at an explicitly pinned commit."""
    validate_repository(repository)
    validate_hash(commit, 40)

    destination = Path(destination)

    require(
        not destination.exists() and not destination.is_symlink(),
        f"Destination already exists: {destination}"
    )

    destination.parent.mkdir(parents=True, exist_ok=True)

    origin = repository

    if local is not None:
        origin = Path(local).resolve(strict=True)
        require(origin.is_dir(), "Invalid local repository")
        require(
            Path(git(origin, "rev-parse", "--show-toplevel")).resolve()
            == origin,
            "Local source is not a repository root"
        )

    git(
        destination.parent,
        "clone", "--no-checkout", "--no-hardlinks",
        "--no-recurse-submodules", "--",
        origin, destination.resolve()
    )

    git(destination, "checkout", "--detach", commit)

    actual = git(destination, "rev-parse", "HEAD")

    require(actual == commit, "Unexpected source revision")

    print(f"Commit {actual}: PASS", flush=True)


def apply_patch(source, patch):
    """Check original tree, patch checksum and resulting tree."""
    target = contained_path(source, patch["apply_at"])
    patchfile = contained_path(HOME, patch["file"])

    require(
        sha256(patchfile) == patch["sha256"],
        f"Patch checksum mismatch: {patchfile.name}"
    )

    original = git(target, "write-tree")

    require(
        original == patch["original_tree"],
        f"Unexpected original tree: {original}"
    )

    git(target, "apply", "--index", "--check", patchfile)
    git(target, "apply", "--index", patchfile)

    result = git(target, "write-tree")

    require(
        result == patch["patched_tree"],
        f"Unexpected patched tree: {result}"
    )

    print(f"Patch {patchfile.name}: PASS", flush=True)
    print(f"Patched tree: {result}", flush=True)

    return result


def prepare_source(dependency, destination, local=None):
    """Prepare a fresh source tree without modifying existing sources."""
    destination = Path(destination).resolve()

    checkout(
        dependency["repository"],
        dependency["commit"],
        destination,
        local
    )

    for sub in dependency["submodules"]:
        path = sub["path"]

        expected = git(
            destination, "rev-parse",
            f"{dependency['commit']}:{path}"
        )

        require(
            expected == sub["commit"],
            f"Unexpected submodule gitlink: {path}"
        )

        target = contained_path(destination, path)

        if target.is_dir() and not any(target.iterdir()):
            target.rmdir()

        local_sub = None

        if local is not None:
            local_sub = contained_path(local, path)

        print(f"Submodule: {path}", flush=True)

        checkout(
            sub["repository"],
            sub["commit"],
            target,
            local_sub
        )

    for patch in dependency["patches"]:
        apply_patch(destination, patch)

    require(
        git(destination, "rev-parse", "HEAD")
        == dependency["commit"],
        "Source revision changed"
    )

    return destination
