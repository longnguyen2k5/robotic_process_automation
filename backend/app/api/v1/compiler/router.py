from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any
import yaml
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import TypeAdapter, ValidationError

from backend.app.api.dependencies.compiler import (
    get_form_inspector_service,
    get_gitops_loader,
    get_symbol_registry_service,
    get_blueprint_registry,
)
from backend.app.api.dependencies.gitops import get_gitops_repo_path
from backend.app.api.v1.compiler.requests import (
    ValidateActionPayloadRequest,
    ValidateBlueprintPayloadRequest,
    ValidateLaunchConfigPayloadRequest,
    ValidateStepPayloadRequest,
    ValidateTargetPayloadRequest,
)
from backend.app.api.v1.compiler.responses import (
    ActionSymbolResponse,
    BlueprintInspectionResponse,
    BlueprintListItemResponse,
    StepSymbolResponse,
    ValidationResultResponse,
)
from backend.app.domains.compiler.application.form_inspector_service import (
    FormInspectorService,
)
from backend.app.domains.compiler.application.blueprint_registry_service import (
    BlueprintRegistryService,
)
from backend.app.domains.compiler.application.symbol_registry_service import (
    SymbolRegistryService,
)
from backend.app.domains.compiler.domain.schemas.action import ActionSchema
from backend.app.domains.compiler.domain.schemas.blueprint import BlueprintSchema
from backend.app.domains.compiler.domain.schemas.steps.app.app_launch_config import (
    AppLaunchConfig,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
    AppTarget,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    StepSchema,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_target import (
    WebTarget,
)
from backend.app.domains.compiler.infrastructure.gitops_loader import GitOpsLoader

logger = logging.getLogger(__name__)

step_type_adapter = TypeAdapter(StepSchema)


router = APIRouter(prefix="/compiler", tags=["Compiler & Schemas"])


@router.get(
    "/blueprints",
    response_model=list[BlueprintListItemResponse],
    summary="Liệt kê danh sách Blueprint trong GitOps repository",
)
def list_available_blueprints(
    repo_path: Path = Depends(get_gitops_repo_path),
) -> list[BlueprintListItemResponse]:
    results: list[BlueprintListItemResponse] = []
    if not repo_path.exists():
        return results

    bp_dir = repo_path / "blueprints"
    search_dirs = [bp_dir] if bp_dir.exists() else [repo_path]

    for root_dir in search_dirs:
        for file_path in root_dir.glob("**/*.yaml"):
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = yaml.safe_load(f)
                if isinstance(data, dict) and "blueprint_id" in data:
                    rel_path = str(file_path.relative_to(repo_path)).replace("\\", "/")
                    results.append(
                        BlueprintListItemResponse(
                            blueprint_id=data.get("blueprint_id", file_path.stem),
                            path=rel_path,
                            description=data.get("description", ""),
                            inputs=data.get("inputs", []) or [],
                        )
                    )
            except Exception:
                continue

    return results


@router.get(
    "/blueprints/{blueprint_id:path}/inspect",
    response_model=BlueprintInspectionResponse,
    summary="Phân tích Blueprint để sinh Dynamic Form Definition",
    description="Tự động trích xuất các trường Intent, Global Context và Presets để Frontend render Form nhập liệu.",
)
def inspect_blueprint(
    blueprint_id: str,
    inspector: FormInspectorService = Depends(get_form_inspector_service),
) -> BlueprintInspectionResponse:
    try:
        data = inspector.inspect_blueprint(blueprint_id)
        return BlueprintInspectionResponse(**data)
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"🔥 Lỗi khi inspect blueprint '{blueprint_id}': {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi phân tích Blueprint: {err}",
        ) from err


@router.get(
    "/blueprints/{blueprint_id:path}/parsed",
    summary="Lấy cây cấu trúc Blueprint đã được phân giải (ParsedBlueprintDTO)",
    description="Trả về JSON chứa các khối Action và danh sách chi tiết các Step bên trong.",
)
def get_parsed_blueprint(
    blueprint_id: str,
    registry: BlueprintRegistryService = Depends(get_blueprint_registry),
) -> Any:
    try:
        data = registry.get_parsed_blueprint(blueprint_id)
        return data
    except FileNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"🔥 Lỗi khi parse blueprint '{blueprint_id}': {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi parse Blueprint: {err}",
        ) from err


@router.post(
    "/validate/blueprint",
    response_model=ValidationResultResponse,
    summary="Validate cú pháp Blueprint Schema",
)
def validate_blueprint_schema(
    payload: ValidateBlueprintPayloadRequest,
    loader: GitOpsLoader = Depends(get_gitops_loader),
) -> ValidationResultResponse:
    raw_dict: dict[str, Any] = {}
    if isinstance(payload.content, str):
        try:
            raw_dict = yaml.safe_load(payload.content)
            if not isinstance(raw_dict, dict):
                return ValidationResultResponse(
                    is_valid=False,
                    schema_type="BlueprintSchema",
                    message="Nội dung YAML không đúng định dạng dictionary.",
                    errors=["Cấu trúc YAML phải là một mapping/dict."],
                )
        except Exception as e:
            return ValidationResultResponse(
                is_valid=False,
                schema_type="BlueprintSchema",
                message=f"Lỗi cú pháp YAML: {e}",
                errors=[str(e)],
            )
    else:
        raw_dict = payload.content

    try:
        BlueprintSchema(**raw_dict)
    except ValidationError as err:
        errors = [f"{e['loc']}: {e['msg']}" for e in err.errors()]
        return ValidationResultResponse(
            is_valid=False,
            schema_type="BlueprintSchema",
            message="Blueprint không đúng chuẩn Schema.",
            errors=errors,
        )

    # Kiểm tra Cyclic Fallbacks nếu có fallback_blueprint_id
    fallback_id = raw_dict.get("fallback_blueprint_id")
    current_bp_id = payload.blueprint_id or raw_dict.get("blueprint_id")
    if fallback_id:
        if current_bp_id and fallback_id == current_bp_id:
            return ValidationResultResponse(
                is_valid=False,
                schema_type="BlueprintSchema",
                message=f"Phát hiện lỗi chu trình Cyclic Fallback: {current_bp_id} trỏ fallback vào chính nó ({fallback_id})",
                errors=[f"Cyclic fallback: {current_bp_id} -> {fallback_id}"],
            )
        try:
            loader.check_cyclic_fallbacks(fallback_id)
        except FileNotFoundError:
            # File fallback có thể đang được soạn thảo hoặc chưa commit
            pass
        except Exception as err:
            return ValidationResultResponse(
                is_valid=False,
                schema_type="BlueprintSchema",
                message=f"Phát hiện lỗi chu trình Cyclic Fallback: {err}",
                errors=[str(err)],
            )

    # Kiểm tra biến inputs được sử dụng trong data_mapping nhưng chưa khai báo trong inputs của Blueprint
    declared_inputs = set(raw_dict.get("inputs") or [])
    missing_inputs: set[str] = set()
    actions_dict = raw_dict.get("actions") or {}
    for stage in ["init", "process", "end"]:
        stage_actions = actions_dict.get(stage) or []
        for act in stage_actions:
            mapping = act.get("data_mapping") or {}
            for v in mapping.values():
                if isinstance(v, str):
                    for match in re.findall(r"inputs\.([a-zA-Z0-9_]+)", v):
                        if match not in declared_inputs:
                            missing_inputs.add(match)

    warnings = []
    if missing_inputs:
        warnings.append(
            f"Biến đầu vào được sử dụng trong data_mapping nhưng chưa khai báo trong 'inputs' của Blueprint: {', '.join(sorted(missing_inputs))}. Khi thực thi, quy trình sẽ báo lỗi nếu không nhận được các biến này."
        )

    return ValidationResultResponse(
        is_valid=True,
        schema_type="BlueprintSchema",
        message="Blueprint Schema hoàn toàn hợp lệ."
        if not warnings
        else "Blueprint hợp lệ nhưng có cảnh báo về biến đầu vào.",
        warnings=warnings,
    )


@router.post(
    "/validate/action",
    response_model=ValidationResultResponse,
    summary="Validate cú pháp Action Schema",
)
def validate_action_schema(
    payload: ValidateActionPayloadRequest,
) -> ValidationResultResponse:
    raw_dict: dict[str, Any] = {}
    if isinstance(payload.content, str):
        try:
            raw_dict = yaml.safe_load(payload.content)
            if not isinstance(raw_dict, dict):
                return ValidationResultResponse(
                    is_valid=False,
                    schema_type="ActionSchema",
                    message="Nội dung YAML không đúng định dạng dictionary.",
                    errors=["Cấu trúc YAML phải là một mapping/dict."],
                )
        except Exception as e:
            return ValidationResultResponse(
                is_valid=False,
                schema_type="ActionSchema",
                message=f"Lỗi cú pháp YAML: {e}",
                errors=[str(e)],
            )
    else:
        raw_dict = payload.content

    try:
        ActionSchema(**raw_dict)
        return ValidationResultResponse(
            is_valid=True,
            schema_type="ActionSchema",
            message="Action Schema hoàn toàn hợp lệ.",
        )
    except ValidationError as err:
        errors = [f"{e['loc']}: {e['msg']}" for e in err.errors()]
        return ValidationResultResponse(
            is_valid=False,
            schema_type="ActionSchema",
            message="Action không đúng chuẩn Schema.",
            errors=errors,
        )


@router.post(
    "/validate/step",
    response_model=ValidationResultResponse,
    summary="Validate cú pháp Step Schema",
)
def validate_step_schema(
    payload: ValidateStepPayloadRequest,
) -> ValidationResultResponse:
    if isinstance(payload.content, str):
        try:
            raw_dict = yaml.safe_load(payload.content)
            if not isinstance(raw_dict, dict):
                return ValidationResultResponse(
                    is_valid=False,
                    schema_type="StepSchema",
                    message="Nội dung YAML/JSON không đúng định dạng dictionary.",
                    errors=["Cấu trúc phải là một mapping/dict."],
                )
        except Exception as e:
            return ValidationResultResponse(
                is_valid=False,
                schema_type="StepSchema",
                message=f"Lỗi cú pháp YAML/JSON: {e}",
                errors=[str(e)],
            )
    else:
        raw_dict = payload.content

    try:
        step_type_adapter.validate_python(raw_dict)
        return ValidationResultResponse(
            is_valid=True,
            schema_type="StepSchema",
            message="Step Schema hoàn toàn hợp lệ.",
        )
    except ValidationError as err:
        errors = [f"{e['loc']}: {e['msg']}" for e in err.errors()]
        return ValidationResultResponse(
            is_valid=False,
            schema_type="StepSchema",
            message="Step không đúng chuẩn Schema.",
            errors=errors,
        )


@router.post(
    "/validate/target",
    response_model=ValidationResultResponse,
    summary="Validate cú pháp Target Schema (WebTarget hoặc AppTarget)",
)
def validate_target_schema(
    payload: ValidateTargetPayloadRequest,
) -> ValidationResultResponse:
    raw_dict: dict[str, Any] = {}
    if isinstance(payload.content, str):
        try:
            raw_dict = yaml.safe_load(payload.content)
            if not isinstance(raw_dict, dict):
                return ValidationResultResponse(
                    is_valid=False,
                    schema_type="TargetSchema",
                    message="Nội dung YAML không đúng định dạng dictionary.",
                    errors=["Cấu trúc YAML phải là một mapping/dict."],
                )
        except Exception as e:
            return ValidationResultResponse(
                is_valid=False,
                schema_type="TargetSchema",
                message=f"Lỗi cú pháp YAML: {e}",
                errors=[str(e)],
            )
    else:
        raw_dict = payload.content

    # Phân loại WebTarget hoặc AppTarget
    has_protocol = "protocol" in raw_dict or (
        isinstance(raw_dict.get("search_order"), list)
        and "protocol" in raw_dict["search_order"]
    )
    has_dom = "dom" in raw_dict or (
        isinstance(raw_dict.get("search_order"), list)
        and "dom" in raw_dict["search_order"]
    )

    if has_protocol and has_dom:
        return ValidationResultResponse(
            is_valid=False,
            schema_type="TargetSchema",
            message="Không thể kết hợp cả 'protocol' (App) và 'dom' (Web) trong cùng một Target.",
            errors=["Target chỉ được là WebTarget (dùng 'dom') hoặc AppTarget (dùng 'protocol')."],
        )

    if has_protocol:
        schema_name = "AppTarget"
    elif has_dom:
        schema_name = "WebTarget"
    else:
        # Nếu chỉ có image/ocr, kiểm tra target_id hoặc thử cả hai
        schema_name = "WebTarget"

    try:
        if schema_name == "AppTarget":
            AppTarget.model_validate(raw_dict)
        elif schema_name == "WebTarget":
            if not has_dom and not has_protocol:
                # Thử AppTarget trước nếu không có dom
                try:
                    AppTarget.model_validate(raw_dict)
                    schema_name = "AppTarget"
                except ValidationError:
                    WebTarget.model_validate(raw_dict)
            else:
                WebTarget.model_validate(raw_dict)
        return ValidationResultResponse(
            is_valid=True,
            schema_type=schema_name,
            message=f"{schema_name} Schema hoàn toàn hợp lệ.",
        )
    except ValidationError as err:
        errors = [f"{e['loc']}: {e['msg']}" for e in err.errors()]
        return ValidationResultResponse(
            is_valid=False,
            schema_type=schema_name,
            message=f"{schema_name} không đúng chuẩn Schema.",
            errors=errors,
        )


@router.post(
    "/validate/launch-config",
    response_model=ValidationResultResponse,
    summary="Validate cú pháp AppLaunchConfig Schema",
)
def validate_launch_config_schema(
    payload: ValidateLaunchConfigPayloadRequest,
) -> ValidationResultResponse:
    raw_dict: dict[str, Any] = {}
    if isinstance(payload.content, str):
        try:
            raw_dict = yaml.safe_load(payload.content)
            if not isinstance(raw_dict, dict):
                return ValidationResultResponse(
                    is_valid=False,
                    schema_type="AppLaunchConfig",
                    message="Nội dung YAML không đúng định dạng dictionary.",
                    errors=["Cấu trúc YAML phải là một mapping/dict."],
                )
        except Exception as e:
            return ValidationResultResponse(
                is_valid=False,
                schema_type="AppLaunchConfig",
                message=f"Lỗi cú pháp YAML: {e}",
                errors=[str(e)],
            )
    else:
        raw_dict = payload.content

    try:
        AppLaunchConfig.model_validate(raw_dict)
        return ValidationResultResponse(
            is_valid=True,
            schema_type="AppLaunchConfig",
            message="AppLaunchConfig Schema hoàn toàn hợp lệ.",
        )
    except ValidationError as err:
        errors = [f"{e['loc']}: {e['msg']}" for e in err.errors()]
        return ValidationResultResponse(
            is_valid=False,
            schema_type="AppLaunchConfig",
            message="AppLaunchConfig không đúng chuẩn Schema.",
            errors=errors,
        )


@router.get(
    "/schemas/{artifact_type}",
    summary="Lấy JSON Schema chính thức từ Pydantic models (step, action, blueprint, target, launch_config)",
)
def get_artifact_schema(artifact_type: str) -> dict[str, Any]:
    """Trả về cấu trúc JSON Schema thời gian thực của Step, Action hoặc Blueprint trực tiếp từ Pydantic."""
    type_lower = artifact_type.lower()
    if type_lower == "step":
        return {
            "artifact_type": "step",
            "format": "json",
            "json_schema": step_type_adapter.json_schema(),
        }
    elif type_lower == "action":
        return {
            "artifact_type": "action",
            "format": "yaml",
            "json_schema": ActionSchema.model_json_schema(),
        }
    elif type_lower == "blueprint":
        return {
            "artifact_type": "blueprint",
            "format": "yaml",
            "json_schema": BlueprintSchema.model_json_schema(),
        }
    elif type_lower in ("target", "target_web", "webtarget"):
        return {
            "artifact_type": "target_web",
            "format": "yaml",
            "json_schema": WebTarget.model_json_schema(),
        }
    elif type_lower in ("target_app", "apptarget"):
        return {
            "artifact_type": "target_app",
            "format": "yaml",
            "json_schema": AppTarget.model_json_schema(),
        }
    elif type_lower in ("launch_config", "applaunchconfig"):
        return {
            "artifact_type": "launch_config",
            "format": "yaml",
            "json_schema": AppLaunchConfig.model_json_schema(),
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Loại artifact không hợp lệ: '{artifact_type}'. Hỗ trợ: 'step', 'action', 'blueprint', 'target_web', 'target_app', 'launch_config'",
        )


@router.get(
    "/symbols/steps",
    response_model=list[StepSymbolResponse],
    summary="Liệt kê toàn bộ Step ID và các biến dynamic placeholder trong GitOps Repo",
)
def list_step_symbols(
    registry_service: SymbolRegistryService = Depends(get_symbol_registry_service),
) -> list[StepSymbolResponse]:
    """Truy xuất danh sách Step symbols qua SymbolRegistryService (có in-memory cache)."""
    symbols = registry_service.get_step_symbols()
    return [
        StepSymbolResponse(
            step_id=s.step_id,
            type=s.type,
            description=s.description,
            required_vars=s.required_vars,
        )
        for s in symbols
    ]


@router.get(
    "/symbols/actions",
    response_model=list[ActionSymbolResponse],
    summary="Liệt kê toàn bộ Action ID và danh sách inputs/outputs trong GitOps Repo",
)
def list_action_symbols(
    registry_service: SymbolRegistryService = Depends(get_symbol_registry_service),
) -> list[ActionSymbolResponse]:
    """Truy xuất danh sách Action symbols qua SymbolRegistryService (có in-memory cache)."""
    symbols = registry_service.get_action_symbols()
    return [
        ActionSymbolResponse(
            action_id=a.action_id,
            description=a.description,
            inputs=a.inputs,
            outputs=a.outputs,
        )
        for a in symbols
    ]


@router.post(
    "/symbols/invalidate",
    summary="Xóa cache Symbol để cập nhật dữ liệu mới nhất khi sửa đổi GitOps",
)
def invalidate_symbol_cache(
    symbol_type: str = "all",
    registry_service: SymbolRegistryService = Depends(get_symbol_registry_service),
) -> dict[str, str]:
    """Làm mới cache symbols thủ công hoặc kích hoạt từ GitOps events."""
    registry_service.invalidate_cache(symbol_type)  # type: ignore
    return {
        "status": "success",
        "message": f"Cache symbols '{symbol_type}' đã được làm mới.",
    }
