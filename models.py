"""Operator settings and runtime status models."""

from __future__ import annotations

import json
from typing import Optional

from pydantic import BaseModel, Field

DEFAULT_RELAYS = [
    "wss://relay.mostro.network",
    "wss://relay.damus.io",
    "wss://nostr.wine",
    "wss://relay.nostr.net",
]


def now() -> int:
    import time

    return int(time.time())


class OperatorSettings(BaseModel):
    user: str
    fee_fraction: float = 0.006
    relays: list[str] = Field(default_factory=list)
    mostrod_path: str = ""
    mostrod_enabled: bool = False
    operator_name: str = ""
    operator_pubkey: str = ""
    lightning_backend: str = "lnd"
    dev_fee_percent: Optional[float] = None
    updated_at: int = Field(default_factory=now)

    @classmethod
    def from_row(cls, row: dict) -> "OperatorSettings":
        data = dict(row)
        raw = data.get("relays") or "[]"
        try:
            data["relays"] = json.loads(raw) if isinstance(raw, str) else list(raw)
        except json.JSONDecodeError:
            data["relays"] = []
        if not data["relays"]:
            data["relays"] = list(DEFAULT_RELAYS)
        data["mostrod_enabled"] = bool(data.get("mostrod_enabled", 0))
        return cls(**data)


class OperatorStatus(BaseModel):
    running: bool = False
    last_health_ok: bool = False
    last_error: str = ""
    mostrod_version: str = ""
    updated_at: int = Field(default_factory=now)

    @classmethod
    def from_row(cls, row: dict) -> "OperatorStatus":
        data = dict(row)
        data["running"] = bool(data.get("running", 0))
        data["last_health_ok"] = bool(data.get("last_health_ok", 0))
        return cls(**data)


class UpdateOperatorSettings(BaseModel):
    fee_fraction: Optional[float] = Field(None, ge=0.0, le=0.05)
    relays: Optional[list[str]] = None
    mostrod_path: Optional[str] = None
    mostrod_enabled: Optional[bool] = None
    operator_name: Optional[str] = None
    operator_pubkey: Optional[str] = None
    lightning_backend: Optional[str] = None
    dev_fee_percent: Optional[float] = Field(None, ge=0.1, le=1.0)
