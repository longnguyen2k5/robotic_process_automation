from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.dependencies.compiler import (
    get_form_inspector_service,
    get_gitops_loader,
)
from backend.app.api.dependencies.gitops import get_gitops_repo_path
from backend.app.api.v1.api_router import api_v1_router


@pytest.fixture
def mock_form_inspector():
    return MagicMock()


@pytest.fixture
def mock_loader():
    return MagicMock()


@pytest.fixture
def client(tmp_path: Path, mock_form_inspector, mock_loader):
    test_app = FastAPI()
    test_app.include_router(api_v1_router)
    test_app.dependency_overrides[get_gitops_repo_path] = lambda: tmp_path
    test_app.dependency_overrides[get_form_inspector_service] = lambda: mock_form_inspector
    test_app.dependency_overrides[get_gitops_loader] = lambda: mock_loader
    with TestClient(test_app) as test_client:
        yield test_client


def test_inspect_blueprint(client, mock_form_inspector):
    mock_form_inspector.inspect_blueprint.return_value = {
        "blueprint_id": "blueprints/pizza.yaml",
        "form_fields": [
            {
                "name": "customer_name",
                "label": "Customer Name",
                "type": "text",
                "required": True,
                "placeholder": "Nhập customer_name...",
            },
            {
                "name": "password",
                "label": "Password",
                "type": "password",
                "required": True,
                "placeholder": "Nhập password...",
            },
        ],
    }

    response = client.get("/api/v1/compiler/blueprints/blueprints/pizza.yaml/inspect")
    assert response.status_code == 200
    data = response.json()
    assert data["blueprint_id"] == "blueprints/pizza.yaml"
    assert len(data["form_fields"]) == 2
    assert data["form_fields"][0]["name"] == "customer_name"
    assert data["form_fields"][0]["label"] == "Customer Name"
    assert data["form_fields"][1]["type"] == "password"



def test_validate_blueprint_valid(client, mock_loader):
    yaml_content = """
blueprint_id: blueprints/test.yaml
description: Test Blueprint
inputs: []
outputs: []
classification:
  department: FINANCE
  sensitivity_level: LOW
actions:
  init: []
  process:
    - name: step_1
      action_id: actions/step1.yaml
  end: []
"""
    response = client.post(
        "/api/v1/compiler/validate/blueprint",
        json={"content": yaml_content, "blueprint_id": "blueprints/test.yaml"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True
    assert data["schema_type"] == "BlueprintSchema"


def test_validate_blueprint_invalid_syntax(client):
    yaml_content = "blueprint_id: [broken yaml"
    response = client.post(
        "/api/v1/compiler/validate/blueprint",
        json={"content": yaml_content},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is False
    assert len(data["errors"]) > 0


def test_validate_action_valid(client):
    yaml_content = """
action_id: actions/login.yaml
inputs: []
outputs: []
steps:
  - step_order: 1
    step_id: steps/click.json
assertions: []
interceptors: []
"""
    response = client.post(
        "/api/v1/compiler/validate/action",
        json={"content": yaml_content},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True


def test_validate_step_valid(client):
    json_content = '{"type": "goto", "step_id": "steps/goto_01", "scope": "browser_main", "target_url": "https://example.com"}'
    response = client.post(
        "/api/v1/compiler/validate/step",
        json={"content": json_content},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is True



def test_validate_step_invalid(client):
    json_content = '{"type": "unknown_action_type"}'
    response = client.post(
        "/api/v1/compiler/validate/step",
        json={"content": json_content},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["is_valid"] is False
