"""mostrod process detection and health (Phase 4 MVP).

This module does not reimplement Mostro operator logic — it wraps the official
`mostrod` binary from https://github.com/MostroP2P/mostro when configured.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Optional

from loguru import logger

from ..models import OperatorSettings, OperatorStatus


@dataclass
class MostrodProbe:
    installed: bool
    path: str
    version: str
    running: bool
    error: str


def resolve_mostrod_path(configured: str) -> str:
    configured = (configured or "").strip()
    if configured and os.path.isfile(configured) and os.access(configured, os.X_OK):
        return configured
    found = shutil.which("mostrod")
    return found or ""


def probe_mostrod(settings: OperatorSettings, status: OperatorStatus) -> MostrodProbe:
    path = resolve_mostrod_path(settings.mostrod_path)
    if not path:
        return MostrodProbe(
            installed=False,
            path="",
            version="",
            running=status.running,
            error="mostrod binary not found — install from MostroP2P/mostro or set path",
        )

    version = ""
    try:
        proc = subprocess.run(
            [path, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        version = (proc.stdout or proc.stderr or "").strip().split("\n")[0][:120]
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"mostrod --version failed: {exc}")
        version = ""

    running = bool(settings.mostrod_enabled and status.running)
    error = status.last_error if not status.last_health_ok else ""
    return MostrodProbe(
        installed=True,
        path=path,
        version=version or status.mostrod_version,
        running=running,
        error=error,
    )


def presence_payload(
    settings: OperatorSettings,
    status: OperatorStatus,
    *,
    extension_version: str,
) -> dict:
    """Public summary for Trato client and admin UI."""
    probe = probe_mostrod(settings, status)
    pubkey = (settings.operator_pubkey or "").strip().lower()
    configured = bool(pubkey and settings.fee_fraction > 0 and settings.relays)
    live_ready = bool(
        configured
        and settings.mostrod_enabled
        and probe.installed
    )
    return {
        "extension": "trato_operator",
        "extension_version": extension_version,
        "mostrod": {
            "installed": probe.installed,
            "enabled": settings.mostrod_enabled,
            "running": probe.running,
            "path": probe.path,
            "version": probe.version,
            "error": probe.error or None,
        },
        "operator": {
            "pubkey": pubkey or None,
            "name": settings.operator_name or None,
            "fee_fraction": settings.fee_fraction,
            "relays": settings.relays,
            "lightning_backend": settings.lightning_backend,
        },
        "configured": configured,
        "ready": live_ready or (configured and not settings.mostrod_enabled),
        "protocol": {
            "name": "Mostro",
            "url": "https://mostro.network/protocol/",
            "operator_info_kind": 38385,
            "dev_fee_note": (
                "mostrod can auto-contribute a % of operator fees to the Mostro "
                "development fund (LNURL to dev Lightning address — separate from "
                "LNbits extension install payments)."
            ),
        },
    }
