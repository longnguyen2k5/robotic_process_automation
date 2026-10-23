# backend/app/domains/runner/infrastructure/client.py
import os

from backend.app.core import config
from temporalio.client import Client


async def get_temporal_client() -> Client:
    """Hàm tạo kết nối tới Temporal Server"""
    temporal_host = os.getenv("TEMPORAL_HOST", config.TEMPORAL_HOST)
    namespace = os.getenv("TEMPORAL_NAMESPACE", config.TEMPORAL_NAMESPACE)

    client = await Client.connect(temporal_host, namespace=namespace)
    return client
