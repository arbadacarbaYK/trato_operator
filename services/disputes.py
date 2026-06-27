"""Coordinator dispute queue for Trato Operator (same LNbits instance)."""

from __future__ import annotations

import time
from typing import Literal

from fastapi import HTTPException
from http import HTTPStatus
from loguru import logger

from .. import crud as op_crud, db
from ..serialize import model_to_dict

Resolution = Literal["release", "refund"]


async def _operator_pubkey() -> str:
    row = await db.fetchone(
        "SELECT user FROM trato_operator_settings ORDER BY updated_at DESC LIMIT 1"
    )
    if not row:
        return ""
    settings = await op_crud.get_settings(row["user"])
    return (settings.operator_pubkey or "").strip().lower()


async def list_disputes() -> list[dict]:
    from trato import crud as trato_crud

    op_pk = await _operator_pubkey()
    return await trato_crud.list_instance_disputes(operator_pubkey=op_pk or None)


async def get_dispute(order_id: str) -> dict:
    from trato import crud as trato_crud

    order = await trato_crud.get_order_by_local_id(order_id)
    if not order or order.status != "dispute":
        raise HTTPException(HTTPStatus.NOT_FOUND, "Dispute not found or already resolved.")
    op_pk = await _operator_pubkey()
    if not order.demo:
        if not op_pk or (order.mostro_pubkey or "").strip().lower() != op_pk:
            raise HTTPException(
                HTTPStatus.NOT_FOUND,
                "This dispute belongs to a foreign operator — not routable on this host.",
            )
    events = await trato_crud.get_events_by_order_id(order_id)
    try:
        import json

        meta = json.loads(order.order_json or "{}")
    except json.JSONDecodeError:
        meta = {}
    order_dict = model_to_dict(order)
    order_dict["dispute_taken"] = bool(meta.get("dispute_taken"))
    order_dict["dispute_taken_at"] = meta.get("dispute_taken_at")
    return {
        "order": order_dict,
        "events": [model_to_dict(e) for e in events],
    }


async def _engine_for_order(order):
    from trato import crud as trato_crud
    from trato.nostr.keys import KeyManager
    from trato.security import decrypt_secret
    from trato.services.messenger import CrudTradeStore
    from trato.services.trade_engine import DemoTradeIO, LnbitsTradeIO, TradeEngine

    identity = await trato_crud.get_identity(order.user)
    if not identity:
        raise HTTPException(HTTPStatus.PRECONDITION_FAILED, "Trader identity missing.")
    settings = await trato_crud.get_settings(order.user)
    keys = KeyManager(
        decrypt_secret(identity.encrypted_mnemonic)
    ).trade_key(order.trade_index).keys
    if order.demo:
        io = DemoTradeIO()
    else:
        io = LnbitsTradeIO(identity.wallet, settings.relays)
    return TradeEngine(io, CrudTradeStore()), keys


def _op_kind(action, order_id: str, payload=None) -> dict:
    from trato.mostro.protocol import Action

    return {
        "version": 1,
        "request_id": None,
        "trade_index": None,
        "id": order_id,
        "action": action.value if isinstance(action, Action) else action,
        "payload": payload,
    }


async def take_dispute(order_id: str, *, solver_label: str = "Coordinator") -> dict:
    from trato import crud as trato_crud
    from trato.mostro.protocol import Action

    detail = await get_dispute(order_id)
    order = await trato_crud.get_order_by_local_id(order_id)
    if not order:
        raise HTTPException(HTTPStatus.NOT_FOUND, "Order not found.")
    try:
        import json

        meta = json.loads(order.order_json or "{}")
    except json.JSONDecodeError:
        meta = {}
    if meta.get("dispute_taken"):
        return detail

    engine, keys = await _engine_for_order(order)
    oid = order.mostro_order_id or order.id
    await engine.apply_incoming(
        order, _op_kind(Action.ADMIN_TOOK_DISPUTE, oid), keys
    )
    await trato_crud.merge_order_json(
        order_id,
        {"dispute_taken": True, "dispute_taken_at": int(time.time())},
    )
    await trato_crud.log_event(
        order.user,
        order_id,
        "in",
        "chat",
        f"{solver_label}: I took this dispute and will mediate here.",
    )
    return await get_dispute(order_id)


async def post_message(order_id: str, text: str, *, solver_label: str = "Coordinator") -> dict:
    from trato import crud as trato_crud

    text = (text or "").strip()
    if not text:
        raise HTTPException(HTTPStatus.BAD_REQUEST, "Message is empty.")
    if len(text) > 2000:
        raise HTTPException(HTTPStatus.BAD_REQUEST, "Message too long.")

    await get_dispute(order_id)  # 404 if not eligible
    order = await trato_crud.get_order_by_local_id(order_id)
    if not order:
        raise HTTPException(HTTPStatus.NOT_FOUND, "Order not found.")

    await trato_crud.log_event(
        order.user,
        order_id,
        "in",
        "chat",
        f"{solver_label}: {text}",
    )
    if not order.demo and order.mostro_order_id:
        logger.info(
            f"trato operator: live dispute message logged locally for {order_id}; "
            "mostrod handles escrow resolution on the network."
        )
    return await get_dispute(order_id)


async def resolve_dispute(
    order_id: str,
    resolution: Resolution,
    *,
    solver_label: str = "Coordinator",
) -> dict:
    from trato import crud as trato_crud
    from trato.mostro.protocol import Action

    await get_dispute(order_id)
    order = await trato_crud.get_order_by_local_id(order_id)
    if not order:
        raise HTTPException(HTTPStatus.NOT_FOUND, "Order not found.")
    if not order.demo:
        raise HTTPException(
            HTTPStatus.PRECONDITION_FAILED,
            "Live escrow resolution must be done in mostrod — this dashboard "
            "can message traders and track status, but cannot move real sats yet.",
        )

    engine, keys = await _engine_for_order(order)
    oid = order.mostro_order_id or order.id

    if resolution == "release":
        await engine.apply_incoming(
            order, _op_kind(Action.ADMIN_SETTLE, oid), keys
        )
        if order.side == "sell":
            await engine.apply_incoming(
                order, _op_kind(Action.HOLD_INVOICE_PAYMENT_SETTLED, oid), keys
            )
        else:
            await engine.apply_incoming(
                order, _op_kind(Action.PURCHASE_COMPLETED, oid), keys
            )
        note = f"{solver_label}: Dispute resolved — Bitcoin released to the buyer."
    else:
        await engine.apply_incoming(
            order, _op_kind(Action.ADMIN_CANCEL, oid), keys
        )
        await engine.apply_incoming(
            order, _op_kind(Action.HOLD_INVOICE_PAYMENT_CANCELED, oid), keys
        )
        note = f"{solver_label}: Dispute resolved — escrow refunded to the seller."

    await trato_crud.log_event(order.user, order_id, "system", "note", note)
    await trato_crud.merge_order_json(
        order_id,
        {"dispute_resolved_at": int(time.time()), "dispute_resolution": resolution},
    )
    return await get_dispute(order_id)
