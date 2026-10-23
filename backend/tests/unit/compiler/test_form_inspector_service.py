from __future__ import annotations

from unittest.mock import MagicMock
import pytest

from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
    ParsedBlueprintDTO,
    SystemClassification,
)
from backend.app.domains.compiler.application.form_inspector_service import (
    FormInspectorService,
)
from backend.app.domains.compiler.domain.schemas.blueprint import (
    BlueprintClassification,
    BlueprintOptions,
)


def test_form_inspector_service_inspect_fields():
    mock_registry = MagicMock()
    dto = ParsedBlueprintDTO(
        blueprint_id="blueprints/checkout.yaml",
        description="Checkout Order",
        inputs=[
            "customer_name",
            "user_password",
            "secret_token",
            "contact_email",
            "landing_url",
            "payment_link",
            "order_amount",
            "item_quantity",
            "custom_note",
        ],
        outputs=[],
        classification=BlueprintClassification(department="SALES", sensitivity_level="LOW"),
        system_classification=SystemClassification(requires_clipboard=False),
        options=BlueprintOptions(),
        init_nodes=[],
        process_nodes=[],
        end_nodes=[],
    )
    mock_registry.get_parsed_blueprint.return_value = dto

    inspector = FormInspectorService(registry_service=mock_registry)
    result = inspector.inspect_blueprint("blueprints/checkout.yaml")

    mock_registry.get_parsed_blueprint.assert_called_once_with("blueprints/checkout.yaml")
    assert result["blueprint_id"] == "blueprints/checkout.yaml"
    fields = {f["name"]: f for f in result["form_fields"]}

    # Kiểm tra type inferring theo logic mới
    assert fields["customer_name"]["type"] == "text"
    assert fields["customer_name"]["label"] == "Customer Name"
    assert fields["customer_name"]["required"] is True

    assert fields["user_password"]["type"] == "password"
    assert fields["secret_token"]["type"] == "password"
    assert fields["contact_email"]["type"] == "email"
    assert fields["landing_url"]["type"] == "url"
    assert fields["payment_link"]["type"] == "url"
    assert fields["order_amount"]["type"] == "number"
    assert fields["item_quantity"]["type"] == "number"
    assert fields["custom_note"]["type"] == "text"
