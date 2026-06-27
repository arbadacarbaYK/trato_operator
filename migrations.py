"""Operator extension database migrations."""

from __future__ import annotations


async def m001_operator_settings(db):
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS trato_operator_settings (
            user TEXT PRIMARY KEY,
            fee_fraction REAL NOT NULL DEFAULT 0.006,
            relays TEXT NOT NULL DEFAULT '[]',
            mostrod_path TEXT NOT NULL DEFAULT '',
            mostrod_enabled INTEGER NOT NULL DEFAULT 0,
            operator_name TEXT NOT NULL DEFAULT '',
            operator_pubkey TEXT NOT NULL DEFAULT '',
            lightning_backend TEXT NOT NULL DEFAULT 'lnd',
            dev_fee_percent REAL,
            updated_at INTEGER NOT NULL DEFAULT 0
        )
        """
    )


async def m002_operator_status(db):
    await db.execute(
        """
        CREATE TABLE IF NOT EXISTS trato_operator_status (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            running INTEGER NOT NULL DEFAULT 0,
            last_health_ok INTEGER NOT NULL DEFAULT 0,
            last_error TEXT NOT NULL DEFAULT '',
            mostrod_version TEXT NOT NULL DEFAULT '',
            updated_at INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    await db.execute(
        """
        INSERT OR IGNORE INTO trato_operator_status (id, running, updated_at)
        VALUES (1, 0, 0)
        """
    )
