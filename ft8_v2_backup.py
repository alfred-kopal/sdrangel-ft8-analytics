#!/usr/bin/env python3

"""Create and verify a consistent SQLite V2 online backup."""

from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import sqlite3
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parent



def database_schema_version(con):
    version = con.execute(
        "PRAGMA user_version"
    ).fetchone()[0]

    if version not in (2, 3, 4):
        raise ValueError(
            f"Unsupported database schema: {version}"
        )

    metadata = con.execute("""
        SELECT value FROM schema_metadata
        WHERE key = 'schema_version'
    """).fetchone()

    if metadata != (str(version),):
        raise ValueError("Database schema metadata mismatch")

    return version


def verify_backup_schema(database, manifest):
    expected = manifest.get("database_schema_version", 2)

    if type(expected) is not int or expected not in (2, 3, 4):
        raise ValueError("Invalid manifest database schema")

    con = sqlite3.connect(
        database.resolve().as_uri() + "?mode=ro",
        uri=True,
        timeout=30
    )

    try:
        actual = database_schema_version(con)

        if actual != expected:
            raise ValueError(
                f"Backup schema mismatch: "
                f"manifest={expected}, database={actual}"
            )
    finally:
        con.close()


def sha256(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()



def rotate_backups(backup_root, config):
    """Retain the newest verified database backups."""

    import re
    import shutil

    retention = int(config["retention_count"])
    minimum = int(config["minimum_verified_backups"])

    if minimum < 2 or retention < minimum:
        raise ValueError("Invalid backup retention policy")

    verified = []

    for directory in sorted(backup_root.iterdir()):

        if directory.is_symlink() or not directory.is_dir():
            continue

        if not re.fullmatch(r"\d{8}T\d{12}Z", directory.name):
            continue

        try:
            manifest_path = directory / "manifest.json"
            database = directory / "ft8_v2.sqlite"
            checksum_file = directory / "SHA256SUMS"

            expected_files = {
                "manifest.json",
                "ft8_v2.sqlite",
                "SHA256SUMS"
            }

            if {p.name for p in directory.iterdir()} != expected_files:
                raise ValueError("Unexpected directory contents")

            if any(
                p.is_symlink() or not p.is_file()
                for p in (manifest_path, database, checksum_file)
            ):
                raise ValueError("Invalid backup files")

            manifest = json.loads(
                manifest_path.read_text(encoding="utf-8")
            )

            if manifest["schema_version"] != 2:
                raise ValueError("Invalid schema version")

            if manifest["database"] != database.name:
                raise ValueError("Invalid database filename")

            if manifest["integrity_check"] != "ok":
                raise ValueError("Integrity verification missing")

            if manifest["foreign_key_violations"] != 0:
                raise ValueError("Foreign key violations")

            if database.stat().st_size != manifest["size_bytes"]:
                raise ValueError("Database size mismatch")

            checksum = sha256(database)

            if checksum != manifest["sha256"]:
                raise ValueError("SHA-256 mismatch")

            verify_backup_schema(database, manifest)

            expected = f"{checksum}  {database.name}"

            if checksum_file.read_text().strip() != expected:
                raise ValueError("Checksum file mismatch")

            verified.append(directory)

        except Exception as exc:
            print(f"WARNING: Backup retained: {directory.name}: {exc}")

    print("\n=== BACKUP ROTATION ===")
    print(f"Verified backups: {len(verified)}")
    print(f"Retention count:  {retention}")
    print(f"Minimum backups:  {minimum}")

    if len(verified) <= retention:
        print("No backup removal required.")
        return

    candidates = verified[:-retention]

    if len(verified) - len(candidates) < minimum:
        raise RuntimeError("Minimum backup count would be violated")

    for directory in candidates:
        shutil.rmtree(directory)
        print(f"Removed old verified backup: {directory.name}")

    print(f"Verified backups retained: {retention}")


def main():

    with (ROOT / "config.local.toml").open("rb") as f:
        settings = tomllib.load(f)

    config = settings["raw_logging"]
    backup_config = settings["backup_v2"]

    if not backup_config["enabled"]:
        print("V2 backup disabled.")
        return

    if not backup_config["verify_integrity"]:
        raise RuntimeError("Integrity verification is mandatory.")

    if not backup_config["verify_sha256"]:
        raise RuntimeError("SHA-256 verification is mandatory.")

    db = (
        ROOT / Path(config["database"]).expanduser()
    ).resolve()

    if db == (ROOT / "ft8.sqlite").resolve():
        raise SystemExit("V1 database protected.")

    if not db.is_file():
        raise SystemExit(f"Database missing: {db}")

    backup_root = (
        ROOT / Path(backup_config["directory"]).expanduser()
    ).resolve()
    backup_root.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now(timezone.utc)
    stamp = timestamp.strftime("%Y%m%dT%H%M%S%fZ")

    final_dir = backup_root / stamp

    with tempfile.TemporaryDirectory(
        prefix=".pending-", dir=backup_root
    ) as temporary:

        staging = Path(temporary) / "backup"
        staging.mkdir()

        backup = staging / "ft8_v2.sqlite"

        src = sqlite3.connect(
            db.as_uri() + "?mode=ro",
            uri=True,
            timeout=30
        )

        dst = sqlite3.connect(backup)

        try:
            database_schema_version(src)

            src.backup(dst, pages=256, sleep=0.1)

            dst.execute("PRAGMA journal_mode=DELETE")
            snapshot_schema_version = database_schema_version(dst)

            integrity = dst.execute(
                "PRAGMA integrity_check"
            ).fetchall()

            if integrity != [("ok",)]:
                raise RuntimeError(
                    f"Integrity check failed: {integrity}"
                )

            violations = dst.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

            if violations:
                raise RuntimeError(
                    "Foreign key check failed"
                )

            telegrams = dst.execute(
                "SELECT COUNT(*) FROM raw_telegrams"
            ).fetchone()[0]

            dst.row_factory = sqlite3.Row

            files = [
                dict(row)
                for row in dst.execute("""
                    SELECT file_id,
                           filename,
                           device_id,
                           inode,
                           imported_offset,
                           imported_records,
                           sha256,
                           status
                    FROM import_files
                    ORDER BY file_id
                """)
            ]

        finally:
            dst.close()
            src.close()

        checksum = sha256(backup)

        manifest = {
            "schema_version": 2,
            "database_schema_version": snapshot_schema_version,
            "backup_created_utc": timestamp.isoformat(),
            "database": backup.name,
            "sha256": checksum,
            "size_bytes": backup.stat().st_size,
            "telegram_count": telegrams,
            "integrity_check": "ok",
            "foreign_key_violations": 0,
            "import_files": files
        }

        (staging / "manifest.json").write_text(
            json.dumps(manifest, indent=4) + "\n",
            encoding="utf-8"
        )

        (staging / "SHA256SUMS").write_text(
            f"{checksum}  {backup.name}\n",
            encoding="utf-8"
        )

        if sha256(backup) != checksum:
            raise RuntimeError("Checksum verification failed")

        staging.rename(final_dir)

    print(f"Backup:                 {final_dir}")
    print(f"Gesicherte Telegramme:   {telegrams}")
    print(f"Gesicherte Importdateien:{len(files):8d}")
    print(f"Dateigroesse:            {manifest['size_bytes']:,} Bytes")
    print(f"SHA-256:                 {checksum}")
    print("Integritaetspruefung:    OK")
    print("Foreign-Key-Pruefung:    OK")
    print("Backup-Verifikation:     OK")

    rotate_backups(backup_root, backup_config)


if __name__ == "__main__":
    main()
