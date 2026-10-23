from __future__ import annotations

from typing import TYPE_CHECKING
from backend.app.domains.runner.infrastructure.client import get_temporal_client

if TYPE_CHECKING:
    from temporalio.client import Client


async def get_temporal() -> Client:
    """Dependency cung cấp Temporal SDK Client."""
    return await get_temporal_client()


__all__ = ["get_temporal"]
