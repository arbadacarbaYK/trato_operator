"""Background health probe for mostrod."""

from __future__ import annotations

import asyncio

from loguru import logger

from . import __version__, crud, db
from .services.mostrod import probe_mostrod


async def wait_for_operator_health():
    """Periodic probe — updates status row for admin UI / Trato presence."""
    while True:
        try:
            status = await crud.get_status()
            # Use first configured operator row as instance template (admin user).
            row = await db.fetchone(
                "SELECT user FROM trato_operator_settings ORDER BY updated_at DESC LIMIT 1"
            )
            if row:
                settings = await crud.get_settings(row["user"])
                probe = probe_mostrod(settings, status)
                await crud.update_status(
                    running=settings.mostrod_enabled and probe.installed,
                    last_health_ok=probe.installed,
                    last_error=probe.error,
                    mostrod_version=probe.version,
                )
        except Exception as exc:  # noqa: BLE001
            logger.debug(f"trato-operator health loop: {exc}")
        await asyncio.sleep(60)
