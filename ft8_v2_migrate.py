#!/usr/bin/env python3
"""Transactional SQLite migration from schema 2 to schema 3."""

SCHEMA_VERSION = 3


def migrate_v2_to_v3(con):
    if con.in_transaction:
        raise RuntimeError("Active transaction")

    con.execute("BEGIN IMMEDIATE")

    try:
        version = con.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        if version != 2:
            raise RuntimeError(
                f"Expected schema 2, found {version}"
            )

        metadata = con.execute("""
            SELECT value FROM schema_metadata
            WHERE key = 'schema_version'
        """).fetchone()

        if metadata != ("2",):
            raise RuntimeError("Schema metadata mismatch")

        con.execute("""
            ALTER TABLE receivers
            ADD COLUMN hardware_type TEXT
        """)

        con.execute("""
            ALTER TABLE raw_telegrams
            ADD COLUMN hardware_type TEXT
        """)

        con.execute("""
            ALTER TABLE raw_telegrams
            ADD COLUMN hardware_serial TEXT
        """)

        con.execute("""
            UPDATE schema_metadata
            SET value = '3'
            WHERE key = 'schema_version'
        """)

        con.execute("PRAGMA user_version=3")

        if con.execute(
            "PRAGMA foreign_key_check"
        ).fetchone() is not None:
            raise RuntimeError("Foreign key violations")

        con.commit()

    except Exception:
        con.rollback()
        raise
