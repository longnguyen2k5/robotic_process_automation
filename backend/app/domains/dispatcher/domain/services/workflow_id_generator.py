from __future__ import annotations

import re
import time
import uuid
from backend.app.domains.dispatcher.domain.interfaces.workflow_id_generator_interface import (
    IWorkflowIdGenerator,
)


class DefaultWorkflowIdGenerator(IWorkflowIdGenerator):
    """
    Triển khai chuẩn của IWorkflowIdGenerator.
    Tạo Workflow ID dạng: wf_{prefix}_{blueprint_slug}_{timestamp}_{short_uuid}
    Ví dụ: wf_bp_pizza_order_1726300000_a1b2c3d4
    """

    def generate(
        self,
        blueprint_id: str,
        custom_prefix: str | None = None,
    ) -> str:
        # Chuẩn hóa blueprint_id: bỏ đuôi .yaml, thay ký tự đặc biệt bằng dấu gạch dưới
        clean_bp = blueprint_id.replace(".yaml", "").replace(".yml", "")
        slug = re.sub(r"[^a-zA-Z0-9_-]", "_", clean_bp).strip("_")
        
        prefix = custom_prefix.strip("_") if custom_prefix else "bp"
        timestamp = int(time.time())
        short_uuid = uuid.uuid4().hex[:8]
        
        return f"wf_{prefix}_{slug}_{timestamp}_{short_uuid}"
