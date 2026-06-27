"""Trato Operator — LNbits extension wrapping the official Mostro daemon (mostrod).

Hosts run this extension to coordinate Lightning escrow on their instance and earn
the published trade fee (Nostr kind 38385). The wire protocol is defined by
Mostro (https://mostro.network/protocol/), not reinvented here.

See docs/OPERATOR_AND_WALLETS.md and docs/ATTRIBUTIONS.md.
"""

from __future__ import annotations

__version__ = "0.1.0"

try:
    from fastapi import APIRouter
    from lnbits.db import Database

    db = Database("ext_trato_operator")

    trato_operator_ext: APIRouter = APIRouter(
        prefix="/trato_operator", tags=["Trato Operator"]
    )

    trato_operator_static_files = [
        {
            "path": "/trato_operator/static",
            "name": "trato_operator_static",
        }
    ]

    scheduled_tasks: list = []

    def trato_operator_start():
        from lnbits.tasks import create_permanent_task

        from .services.lnbits_sync import sync_installed_extension_tile
        from .tasks import wait_for_operator_health

        scheduled_tasks.append(
            create_permanent_task(sync_installed_extension_tile)
        )
        scheduled_tasks.append(create_permanent_task(wait_for_operator_health))

    def trato_operator_stop():
        for task in scheduled_tasks:
            try:
                task.cancel()
            except Exception:  # noqa: BLE001
                pass

    def _register_routes() -> None:
        from .views import trato_operator_generic_router
        from .views_api import trato_operator_api_router

        trato_operator_ext.include_router(trato_operator_generic_router)
        trato_operator_ext.include_router(trato_operator_api_router)

    _register_routes()

    LNBITS_AVAILABLE = True
except ImportError:  # pragma: no cover
    LNBITS_AVAILABLE = False
