"""JSON API for Trato Operator (mostrod wrapper)."""

from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter, Depends, HTTPException
from lnbits.decorators import WalletTypeInfo, require_admin_key
from pydantic import BaseModel

from . import __version__, crud, db
from .models import DEFAULT_RELAYS, UpdateOperatorSettings
from .nostr_pubkey import normalize_operator_pubkey
from .services.dashboard import gather_dashboard
from .services.disputes import get_dispute, list_disputes, post_message, resolve_dispute, take_dispute
from .services.mostrod import presence_payload, probe_mostrod
from .serialize import model_to_dict

trato_operator_api_router = APIRouter()


@trato_operator_api_router.get("/api/v1/health")
async def api_health():
    """Public extension health (no secrets)."""
    status = await crud.get_status()
    return {
        "extension": "trato_operator",
        "version": __version__,
        "status": model_to_dict(status),
    }


@trato_operator_api_router.get("/api/v1/presence")
async def api_presence():
    """Public: can Trato route trades to this instance's operator?"""
    status = await crud.get_status()
    row = await db.fetchone(
        "SELECT user FROM trato_operator_settings ORDER BY updated_at DESC LIMIT 1"
    )
    if row:
        settings = await crud.get_settings(row["user"])
    else:
        settings = crud.unsaved_defaults(user_id="")
    return presence_payload(settings, status, extension_version=__version__)


@trato_operator_api_router.get("/api/v1/dashboard")
async def api_dashboard(key_info: WalletTypeInfo = Depends(require_admin_key)):
    """Instance ops snapshot: order book, messenger, trades, escrow."""
    return await gather_dashboard(extension_version=__version__)


@trato_operator_api_router.get("/api/v1/settings")
async def api_get_settings(key_info: WalletTypeInfo = Depends(require_admin_key)):
    return await crud.get_settings(key_info.wallet.user)


@trato_operator_api_router.put("/api/v1/settings")
async def api_update_settings(
    data: UpdateOperatorSettings,
    key_info: WalletTypeInfo = Depends(require_admin_key),
):
    settings = await crud.get_settings(key_info.wallet.user)
    if data.fee_fraction is not None:
        settings.fee_fraction = data.fee_fraction
    if data.relays is not None:
        settings.relays = [r.strip() for r in data.relays if r.strip()]
        if not settings.relays:
            settings.relays = list(DEFAULT_RELAYS)
    if data.mostrod_path is not None:
        settings.mostrod_path = data.mostrod_path.strip()
    if data.mostrod_enabled is not None:
        settings.mostrod_enabled = data.mostrod_enabled
    if data.operator_name is not None:
        settings.operator_name = data.operator_name.strip()
    if data.operator_pubkey is not None:
        raw = data.operator_pubkey.strip()
        if raw:
            normalized = normalize_operator_pubkey(raw)
            if not normalized:
                raise HTTPException(
                    HTTPStatus.BAD_REQUEST,
                    "Invalid operator pubkey — use 64-character hex or an npub.",
                )
            settings.operator_pubkey = normalized
        else:
            settings.operator_pubkey = ""
    if data.lightning_backend is not None:
        settings.lightning_backend = data.lightning_backend.strip().lower()
    if data.dev_fee_percent is not None:
        settings.dev_fee_percent = data.dev_fee_percent

    probe = probe_mostrod(settings, await crud.get_status())
    if settings.mostrod_enabled and not probe.installed:
        raise HTTPException(
            HTTPStatus.PRECONDITION_FAILED,
            probe.error or "Install mostrod or set a valid binary path before enabling.",
        )
    return await crud.upsert_settings(settings)


class DisputeMessageBody(BaseModel):
    text: str


class DisputeResolveBody(BaseModel):
    resolution: str  # release | refund


@trato_operator_api_router.get("/api/v1/disputes")
async def api_list_disputes(key_info: WalletTypeInfo = Depends(require_admin_key)):
    """Open disputes on this instance (demo + host-operator trades)."""
    items = await list_disputes()
    return {"disputes": items, "count": len(items)}


@trato_operator_api_router.get("/api/v1/disputes/{order_id}")
async def api_get_dispute(
    order_id: str,
    key_info: WalletTypeInfo = Depends(require_admin_key),
):
    return await get_dispute(order_id)


@trato_operator_api_router.post("/api/v1/disputes/{order_id}/take")
async def api_take_dispute(
    order_id: str,
    key_info: WalletTypeInfo = Depends(require_admin_key),
):
    settings = await crud.get_settings(key_info.wallet.user)
    label = settings.operator_name.strip() or "Coordinator"
    return await take_dispute(order_id, solver_label=label)


@trato_operator_api_router.post("/api/v1/disputes/{order_id}/message")
async def api_dispute_message(
    order_id: str,
    data: DisputeMessageBody,
    key_info: WalletTypeInfo = Depends(require_admin_key),
):
    settings = await crud.get_settings(key_info.wallet.user)
    label = settings.operator_name.strip() or "Coordinator"
    return await post_message(order_id, data.text, solver_label=label)


@trato_operator_api_router.post("/api/v1/disputes/{order_id}/resolve")
async def api_resolve_dispute(
    order_id: str,
    data: DisputeResolveBody,
    key_info: WalletTypeInfo = Depends(require_admin_key),
):
    resolution = (data.resolution or "").strip().lower()
    if resolution not in ("release", "refund"):
        raise HTTPException(
            HTTPStatus.BAD_REQUEST,
            "resolution must be 'release' (buyer wins) or 'refund' (seller wins).",
        )
    settings = await crud.get_settings(key_info.wallet.user)
    label = settings.operator_name.strip() or "Coordinator"
    return await resolve_dispute(order_id, resolution, solver_label=label)  # type: ignore[arg-type]
