"""Admin UI for Trato Operator."""

from __future__ import annotations

import json
from http import HTTPStatus
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from lnbits.core.crud import get_account, get_user_from_account
from lnbits.core.db import db
from lnbits.core.models import User
from lnbits.decorators import (
    _get_account_from_token,
    check_access_token,
    check_user_extension_access,
)
from lnbits.helpers import template_renderer

from .models import DEFAULT_RELAYS

trato_operator_generic_router = APIRouter()

_EXT_ID = "trato_operator"


def operator_renderer():
    return template_renderer(["trato_operator/templates"])


def _gate(
    request: Request,
    *,
    title: str,
    lead: str,
    detail: str = "",
    hint: str = "",
    show_login: bool = False,
    show_extensions: bool = False,
    status_code: int = HTTPStatus.FORBIDDEN,
) -> HTMLResponse:
    return operator_renderer().TemplateResponse(
        "trato_operator/gate.html",
        {
            "request": request,
            "title": title,
            "lead": lead,
            "detail": detail,
            "hint": hint,
            "show_login": show_login,
            "show_extensions": show_extensions,
        },
        status_code=status_code,
    )


async def _optional_user(
    request: Request,
    access_token: Annotated[str | None, Depends(check_access_token)] = None,
    usr: UUID | None = None,
) -> User | None:
    """Resolve the logged-in user without enforcing extension access."""
    async with db.connect() as conn:
        account = None
        if access_token:
            try:
                account = await _get_account_from_token(
                    access_token,
                    request.url.path,
                    request.method,
                    conn=conn,
                )
            except HTTPException:
                return None
        elif usr is not None:
            account = await get_account(usr.hex, conn=conn)
        if not account:
            return None
        return await get_user_from_account(account, conn=conn)


@trato_operator_generic_router.get("/", response_class=HTMLResponse)
async def index(
    request: Request,
    user: User | None = Depends(_optional_user),
):
    if user is None:
        return _gate(
            request,
            title="Login required",
            lead="Please log in as an LNbits admin or superuser to open Trato Operator.",
            detail="This page configures the mostrod daemon for your instance — not a public URL.",
            hint="Use the superuser account (or an admin user) on this LNbits server, then return here.",
            show_login=True,
            status_code=HTTPStatus.UNAUTHORIZED,
        )

    if not user.admin:
        who = user.username or user.id[:8]
        return _gate(
            request,
            title="Admin required",
            lead="Please log in as an LNbits superuser or instance admin to proceed.",
            detail=f"You are signed in as “{who}”, which does not have operator admin rights.",
            hint=(
                "Ask the host to add your user ID to Admin users in LNbits settings, "
                "or log in with the superuser account."
            ),
            show_login=True,
            status_code=HTTPStatus.FORBIDDEN,
        )

    async with db.connect() as conn:
        ext_status = await check_user_extension_access(user.id, _EXT_ID, conn=conn)
    if not ext_status.success:
        return _gate(
            request,
            title="Extension not enabled",
            lead="Enable Trato Operator for your account, then reload this page.",
            detail=ext_status.message or "",
            hint="LNbits → Extensions → Trato Operator → Enable (admin install is separate).",
            show_extensions=True,
            status_code=HTTPStatus.FORBIDDEN,
        )

    admin_api_key = ""
    trato_identity_npub = ""
    trato_identity_pubkey = ""
    try:
        from trato import crud as trato_crud

        identity = await trato_crud.get_identity(user.id)
        preferred_wallet_id = identity.wallet if identity else None
        if identity:
            trato_identity_npub = identity.identity_npub or ""
            trato_identity_pubkey = identity.identity_pubkey or ""
        for wallet in user.wallets or []:
            if preferred_wallet_id and wallet.id == preferred_wallet_id:
                admin_api_key = str(wallet.adminkey or "")
                break
        if not admin_api_key and user.wallets:
            admin_api_key = str(user.wallets[0].adminkey or "")
    except Exception:
        if user.wallets:
            admin_api_key = str(user.wallets[0].adminkey or "")

    return operator_renderer().TemplateResponse(
        "trato_operator/index.html",
        {
            "request": request,
            "user_json": json.dumps(user.json()),
            "admin_api_key": admin_api_key,
            "trato_identity_npub": trato_identity_npub,
            "trato_identity_pubkey": trato_identity_pubkey,
            "default_relays_json": json.dumps(DEFAULT_RELAYS),
        },
    )
