import pytest
from backend.app.api.v1.compiler.requests import (
    ValidateLaunchConfigPayloadRequest,
    ValidateTargetPayloadRequest,
)
from backend.app.api.v1.compiler.router import (
    get_artifact_schema,
    validate_launch_config_schema,
    validate_target_schema,
)


def test_validate_target_schema_webtarget_valid():
    payload = ValidateTargetPayloadRequest(
        content={
            "target_id": "domains/pizza/inventory/targets/BTN_SUBMIT",
            "name": "Submit Button",
            "dom": {
                "target": {
                    "physical": {"tag_name": "button"}
                }
            },
        }
    )
    res = validate_target_schema(payload)
    assert res.is_valid is True
    assert res.schema_type == "WebTarget"


def test_validate_target_schema_apptarget_valid():
    payload = ValidateTargetPayloadRequest(
        content="""
target_id: domains/sap/inventory/targets/BTN_LOGIN
name: "SAP Login"
protocol:
  engine: "uia"
  path:
    - name: "Logon"
      control_type: "Button"
"""
    )
    res = validate_target_schema(payload)
    assert res.is_valid is True
    assert res.schema_type == "AppTarget"


def test_validate_target_schema_invalid():
    payload = ValidateTargetPayloadRequest(
        content={"invalid_field": "test"}
    )
    res = validate_target_schema(payload)
    assert res.is_valid is False
    assert len(res.errors) > 0


def test_validate_launch_config_schema_valid():
    payload = ValidateLaunchConfigPayloadRequest(
        content="""
config_id: domains/sap/inventory/launch_configs/SAP
command:
  - "saplogon.exe"
args:
  - "/client=100"
"""
    )
    res = validate_launch_config_schema(payload)
    assert res.is_valid is True
    assert res.schema_type == "AppLaunchConfig"


def test_validate_launch_config_schema_invalid():
    payload = ValidateLaunchConfigPayloadRequest(
        content={"invalid": 123}
    )
    res = validate_launch_config_schema(payload)
    assert res.is_valid is False
    assert len(res.errors) > 0


def test_get_artifact_schemas_for_inventory():
    web_schema = get_artifact_schema("target_web")
    assert web_schema["artifact_type"] == "target_web"
    assert "properties" in web_schema["json_schema"]

    app_schema = get_artifact_schema("target_app")
    assert app_schema["artifact_type"] == "target_app"

    launch_schema = get_artifact_schema("launch_config")
    assert launch_schema["artifact_type"] == "launch_config"
