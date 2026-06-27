"""Instance dashboard payload for the Trato Operator admin UI."""

from __future__ import annotations

from .. import crud as op_crud, db
from ..services.mostrod import presence_payload, probe_mostrod
from ..serialize import model_to_dict


async def gather_dashboard(*, extension_version: str) -> dict:
    """Roll up Trato daemons + instance trade totals (no secrets)."""
    status = await op_crud.get_status()
    row = await db.fetchone(
        "SELECT user FROM trato_operator_settings ORDER BY updated_at DESC LIMIT 1"
    )
    if row:
        op_settings = await op_crud.get_settings(row["user"])
    else:
        op_settings = op_crud.unsaved_defaults(user_id="")

    probe = probe_mostrod(op_settings, status)
    presence = presence_payload(
        op_settings, status, extension_version=extension_version
    )

    orderbook: dict = {}
    messenger: dict = {}
    escrow: dict = {}
    instance: dict = {}

    try:
        from trato import crud as trato_crud
        from trato.services.escrow import escrow_health
        from trato.services.messenger import messenger as trade_messenger
        from trato.services.relay import orderbook as book

        # Include demo gap-fill platforms (e.g. RoboSats) so operator view
        # matches the takeable book demo users see on this instance.
        orderbook = book.stats(demo_seed=True)
        messenger = trade_messenger.stats()
        escrow = escrow_health()
        instance = await trato_crud.instance_stats()
        disputes = await trato_crud.list_instance_disputes(
            operator_pubkey=(op_settings.operator_pubkey or "").strip().lower() or None
        )
    except Exception as exc:  # noqa: BLE001
        orderbook = {"running": False, "last_error": str(exc)}
        messenger = {"running": False, "last_error": str(exc)}
        escrow = {"ready_for_real_escrow": False, "message": str(exc)}
        instance = {}
        disputes = []

    return {
        "orderbook": orderbook,
        "messenger": messenger,
        "escrow": escrow,
        "instance": instance,
        "disputes": {"open": len(disputes), "items": disputes[:20]},
        "operator": presence,
        "mostrod_probe": {
            "installed": probe.installed,
            "running": probe.running,
            "version": probe.version,
            "error": probe.error,
        },
        "extension_status": model_to_dict(status),
    }
