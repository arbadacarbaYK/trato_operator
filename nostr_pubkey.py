"""Operator pubkey normalization (hex or npub). Standalone — no trato import."""

from __future__ import annotations


def normalize_operator_pubkey(value: str | None) -> str | None:
    if not value:
        return None
    raw = value.strip()
    if not raw:
        return None
    if raw.lower().startswith("npub"):
        try:
            from nostr_sdk import PublicKey

            return PublicKey.parse(raw).to_hex().lower()
        except Exception:  # noqa: BLE001
            return None
    hexed = raw.lower()
    if len(hexed) == 64 and all(c in "0123456789abcdef" for c in hexed):
        return hexed
    return None
