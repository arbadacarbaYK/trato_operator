"""Keep LNbits core metadata aligned with this extension's config.json."""

from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

_EXT_ID = "trato_operator"


def _config_path() -> Path:
    return Path(__file__).resolve().parent.parent / "config.json"


def expected_tile_url() -> str:
    with open(_config_path()) as f:
        tile = (json.load(f).get("tile") or "").strip()
    if not tile:
        raise ValueError("trato_operator config.json missing tile")
    expected = f"/{_EXT_ID}/static/image/operator.png"
    if tile != expected:
        raise ValueError(f"unexpected tile URL: {tile!r} (want {expected!r})")
    return tile


async def sync_installed_extension_tile() -> None:
    """Refresh installed_extensions.icon from config (fixes stale hyphenated paths)."""
    try:
        tile = expected_tile_url()
        from lnbits.core import db as core_db

        await core_db.execute(
            """
            UPDATE installed_extensions
            SET icon = :tile
            WHERE id = :ext_id
              AND (icon IS NULL OR icon != :tile)
            """,
            {"tile": tile, "ext_id": _EXT_ID},
        )
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"trato_operator tile sync: {exc}")
