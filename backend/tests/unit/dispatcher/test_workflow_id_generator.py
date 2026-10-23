import re
import pytest
from backend.app.domains.dispatcher.domain.services.workflow_id_generator import (
    DefaultWorkflowIdGenerator,
)


def test_default_workflow_id_generator_format():
    generator = DefaultWorkflowIdGenerator()
    wf_id = generator.generate("blueprints/order_pizza.yaml")

    assert wf_id.startswith("wf_bp_blueprints_order_pizza_")
    # Kiểm tra format có chứa timestamp và short uuid
    parts = wf_id.split("_")
    assert len(parts) >= 5
    assert len(parts[-1]) == 8  # 8 hex chars


def test_default_workflow_id_generator_custom_prefix():
    generator = DefaultWorkflowIdGenerator()
    wf_id = generator.generate("checkout_flow", custom_prefix="cron_job")

    assert wf_id.startswith("wf_cron_job_checkout_flow_")


def test_default_workflow_id_generator_uniqueness():
    generator = DefaultWorkflowIdGenerator()
    id1 = generator.generate("blueprint_a")
    id2 = generator.generate("blueprint_a")

    assert id1 != id2
