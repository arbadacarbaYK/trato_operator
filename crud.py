"""CRUD for Trato Operator extension."""

from __future__ import annotations

import json
from typing import Optional

from . import db
from .models import DEFAULT_RELAYS, OperatorSettings, OperatorStatus, now


async def get_settings(user_id: str) -> OperatorSettings:
    row = await db.fetchone(
        "SELECT * FROM trato_operator_settings WHERE user = :user",
        {"user": user_id},
    )
    if row:
        settings = OperatorSettings.from_row(dict(row))
        if not settings.relays:
            settings.relays = list(DEFAULT_RELAYS)
            await upsert_settings(settings)
        return settings
    settings = unsaved_defaults(user_id)
    await upsert_settings(settings)
    return settings


def unsaved_defaults(user_id: str = "") -> OperatorSettings:
    """In-memory defaults — not written until upsert_settings."""
    return OperatorSettings(
        user=user_id,
        relays=list(DEFAULT_RELAYS),
        updated_at=now(),
    )


async def upsert_settings(settings: OperatorSettings) -> OperatorSettings:
    settings.updated_at = now()
    await db.execute(
        """
        INSERT INTO trato_operator_settings (
            user, fee_fraction, relays, mostrod_path, mostrod_enabled,
            operator_name, operator_pubkey, lightning_backend,
            dev_fee_percent, updated_at
        ) VALUES (
            :user, :fee_fraction, :relays, :mostrod_path, :mostrod_enabled,
            :operator_name, :operator_pubkey, :lightning_backend,
            :dev_fee_percent, :updated_at
        )
        ON CONFLICT(user) DO UPDATE SET
            fee_fraction = excluded.fee_fraction,
            relays = excluded.relays,
            mostrod_path = excluded.mostrod_path,
            mostrod_enabled = excluded.mostrod_enabled,
            operator_name = excluded.operator_name,
            operator_pubkey = excluded.operator_pubkey,
            lightning_backend = excluded.lightning_backend,
            dev_fee_percent = excluded.dev_fee_percent,
            updated_at = excluded.updated_at
        """,
        {
            "user": settings.user,
            "fee_fraction": settings.fee_fraction,
            "relays": json.dumps(settings.relays),
            "mostrod_path": settings.mostrod_path,
            "mostrod_enabled": int(settings.mostrod_enabled),
            "operator_name": settings.operator_name,
            "operator_pubkey": settings.operator_pubkey,
            "lightning_backend": settings.lightning_backend,
            "dev_fee_percent": settings.dev_fee_percent,
            "updated_at": settings.updated_at,
        },
    )
    return settings


async def get_status() -> OperatorStatus:
    row = await db.fetchone(
        "SELECT running, last_health_ok, last_error, mostrod_version, updated_at "
        "FROM trato_operator_status WHERE id = 1"
    )
    if not row:
        return OperatorStatus()
    return OperatorStatus.from_row(dict(row))


async def update_status(**fields) -> OperatorStatus:
    current = await get_status()
    for key, value in fields.items():
        if hasattr(current, key):
            setattr(current, key, value)
    current.updated_at = now()
    await db.execute(
        """
        UPDATE trato_operator_status SET
            running = :running,
            last_health_ok = :last_health_ok,
            last_error = :last_error,
            mostrod_version = :mostrod_version,
            updated_at = :updated_at
        WHERE id = 1
        """,
        {
            "running": int(current.running),
            "last_health_ok": int(current.last_health_ok),
            "last_error": current.last_error or "",
            "mostrod_version": current.mostrod_version or "",
            "updated_at": current.updated_at,
        },
    )
    return current
