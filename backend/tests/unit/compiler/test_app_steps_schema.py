import pytest
from pydantic import TypeAdapter, ValidationError

from backend.app.domains.compiler.domain.schemas.steps.app.app_steps import (
    AppClearStep,
    AppClickStep,
    AppExtractStep,
    AppFillStep,
    AppHoverStep,
    AppKeyPressStep,
    AppLaunchStep,
    AppWaitForElementStep,
    WaitForWindowStep,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_launch_config import (
    AppLaunchConfig,
    AppLifecycle,
    AppLifecycleHook,
    StartupProbe,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
    AppProtocolSelector,
    AppTarget,
    HwndNode,
    HwndProtocolSelector,
    JavaNode,
    JavaProtocolSelector,
    UiaNode,
    UiaProtocolSelector,
)
from backend.app.domains.compiler.domain.schemas.steps.common.target_primitives import (
    ImageSelector,
    OcrSelector,
    RectRegion,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import StepSchema


@pytest.fixture
def step_adapter():
    return TypeAdapter(StepSchema)


class TestAppTargetSchema:
    def test_valid_app_target_with_uia_protocol(self):
        target = AppTarget(
            target_id="domains/sap/inventory/targets/BTN_LOGIN",
            name="SAP Login Button",
            protocol=UiaProtocolSelector(
                engine="uia",
                path=[
                    UiaNode(name="SAP Easy Access", control_type="Window"),
                    UiaNode(automation_id="btnLogin", control_type="Button"),
                ],
            ),
        )
        assert target.target_id == "domains/sap/inventory/targets/BTN_LOGIN"
        assert target.protocol is not None
        assert target.protocol.engine == "uia"
        assert len(target.protocol.path) == 2
        assert target.protocol.path[0].name == "SAP Easy Access"
        assert target.protocol.path[1].automation_id == "btnLogin"
        assert target.search_order == ["protocol", "image", "ocr"]

    def test_valid_app_target_with_hwnd_protocol(self):
        # engine="hwnd"
        target_hwnd = AppTarget(
            target_id="domains/legacy/inventory/targets/BTN_OK",
            protocol=HwndProtocolSelector(
                engine="hwnd",
                path=[
                    HwndNode(class_name="#32770", title="Dialog"),
                    HwndNode(class_name="Button", control_id=1, title="OK"),
                ],
            ),
        )
        assert target_hwnd.protocol.engine == "hwnd"
        assert len(target_hwnd.protocol.path) == 2
        assert target_hwnd.protocol.path[1].control_id == 1

        # engine="win32" alias
        data_win32 = {
            "target_id": "domains/legacy/inventory/targets/INPUT_TEXT",
            "protocol": {
                "engine": "win32",
                "path": [{"class_name": "Edit", "control_id": 1001}],
            },
        }
        target_win32 = AppTarget.model_validate(data_win32)
        assert target_win32.protocol.engine == "win32"
        assert target_win32.protocol.path[0].class_name == "Edit"

    def test_valid_app_target_with_java_protocol(self):
        # engine="java"
        target_java = AppTarget(
            target_id="domains/banking/inventory/targets/JAVA_SUBMIT",
            name="Java Submit Button",
            protocol=JavaProtocolSelector(
                engine="java",
                path=[
                    JavaNode(role="frame", name="Main Window"),
                    JavaNode(
                        role="push button", name="Submit", index_in_parent=2
                    ),
                ],
            ),
        )
        assert target_java.protocol.engine == "java"
        assert len(target_java.protocol.path) == 2
        assert target_java.protocol.path[1].role == "push button"
        assert target_java.protocol.path[1].index_in_parent == 2

        # engine="jab" alias
        data_jab = {
            "target_id": "domains/banking/inventory/targets/JAVA_INPUT",
            "protocol": {
                "engine": "jab",
                "path": [{"role": "text", "name": "Account No"}],
            },
        }
        target_jab = AppTarget.model_validate(data_jab)
        assert target_jab.protocol.engine == "jab"
        assert target_jab.protocol.path[0].name == "Account No"

    def test_empty_path_raises_validation_error(self):
        with pytest.raises(ValidationError) as exc:
            AppTarget.model_validate({
                "target_id": "domains/sap/inventory/targets/INVALID",
                "protocol": {
                    "engine": "uia",
                    "path": [],
                },
            })
        assert "should have at least 1 item" in str(exc.value)

    def test_empty_node_without_identifiers_raises_error(self):
        with pytest.raises(ValidationError) as exc:
            AppTarget.model_validate({
                "target_id": "domains/sap/inventory/targets/INVALID",
                "protocol": {
                    "engine": "uia",
                    "path": [{}],
                },
            })
        assert "phải có ít nhất một thuộc tính định danh" in str(exc.value)

    def test_extra_cross_protocol_fields_raise_error(self):
        # Truyền 'role' (Java) vào UiaNode
        with pytest.raises(ValidationError) as exc:
            AppTarget.model_validate({
                "target_id": "domains/sap/inventory/targets/INVALID",
                "protocol": {
                    "engine": "uia",
                    "path": [{"role": "push button", "name": "Save"}],
                },
            })
        assert "extra_forbidden" in str(exc.value)

        # Truyền 'automation_id' (UIA) vào HwndNode
        with pytest.raises(ValidationError) as exc:
            AppTarget.model_validate({
                "target_id": "domains/legacy/inventory/targets/INVALID",
                "protocol": {
                    "engine": "hwnd",
                    "path": [{"automation_id": "btnSave"}],
                },
            })
        assert "extra_forbidden" in str(exc.value)

    def test_invalid_engine_raises_validation_error(self):
        with pytest.raises(ValidationError) as exc:
            AppTarget.model_validate({
                "target_id": "domains/sap/inventory/targets/INVALID",
                "protocol": {
                    "engine": "unsupported_protocol",
                    "path": [{"name": "Save"}],
                },
            })
        assert "Input tag 'unsupported_protocol' found using 'engine'" in str(
            exc.value
        )

    def test_valid_app_target_with_image_and_ocr(self):
        target = AppTarget(
            target_id="domains/crm/inventory/targets/BTN_EXPORT",
            image=ImageSelector(
                template_image_path="domains/crm/inventory/assets/export.png",
                confidence=0.9,
                search_region=RectRegion(x=100, y=200, width=500, height=300),
            ),
            ocr=OcrSelector(
                text="Export to Excel",
                match_mode="contains",
            ),
            search_order=["image", "ocr"],
        )
        assert target.protocol is None
        assert target.image.confidence == 0.9
        assert target.ocr.text == "Export to Excel"
        assert target.search_order == ["image", "ocr"]

    def test_app_target_requires_at_least_one_mechanism(self):
        with pytest.raises(ValidationError) as exc:
            AppTarget(target_id="invalid/target/without/selectors")
        assert "bắt buộc phải định nghĩa ít nhất một cơ chế" in str(exc.value)

    def test_app_launch_config_k8s_spec(self):
        # Kiểm tra khởi tạo theo chuẩn Kubernetes (hỗ trợ camelCase alias)
        data = {
            "config_id": "  domains/sap/inventory/launch_configs/SAP_LOGON  ",
            "command": ["  C:\\Program Files\\SAP\\FrontEnd\\SAPgui\\saplogon.exe  "],
            "args": ["  /app  ", "  prod  "],
            "workingDir": "  C:\\Program Files\\SAP\\FrontEnd\\SAPgui  ",
            "env": {"  SAP_ENV  ": "  production  "},
            "startupProbe": {
                "windowTitlePattern": "  SAP Logon.*  ",
                "processName": "  saplogon.exe  ",
                "initialDelaySeconds": 2.0,
                "timeoutSeconds": 30.0,
            },
            "lifecycle": {
                "postStart": {
                    "action": "bring_to_front",
                }
            },
        }
        config = AppLaunchConfig.model_validate(data)
        assert config.config_id == "domains/sap/inventory/launch_configs/SAP_LOGON"
        assert config.command == [
            "C:\\Program Files\\SAP\\FrontEnd\\SAPgui\\saplogon.exe"
        ]
        assert config.args == ["/app", "prod"]
        assert config.working_dir == "C:\\Program Files\\SAP\\FrontEnd\\SAPgui"
        assert config.env == {"SAP_ENV": "production"}
        assert config.startup_probe is not None
        assert config.startup_probe.window_title_pattern == "SAP Logon.*"
        assert config.startup_probe.process_name == "saplogon.exe"
        assert config.startup_probe.initial_delay_seconds == 2.0
        assert config.startup_probe.timeout_seconds == 30.0
        assert config.lifecycle is not None
        assert config.lifecycle.post_start.action == "bring_to_front"

    def test_app_launch_config_empty_command_raises_error(self):
        with pytest.raises(ValidationError):
            AppLaunchConfig.model_validate({
                "config_id": "test_cfg",
                "command": [],
            })

        with pytest.raises(ValidationError):
            AppLaunchConfig.model_validate({
                "config_id": "test_cfg",
                "command": ["   "],
            })

    def test_app_launch_config_forbids_privilege_escalation(self):
        # Tuyệt đối cấm các trường privileged, securityContext
        with pytest.raises(ValidationError):
            AppLaunchConfig.model_validate({
                "config_id": "test_cfg",
                "command": ["notepad.exe"],
                "privileged": True,
            })

        with pytest.raises(ValidationError):
            AppLaunchConfig.model_validate({
                "config_id": "test_cfg",
                "command": ["notepad.exe"],
                "securityContext": {"runAsUser": 0},
            })


class TestAppStepsSchema:
    def test_app_click_step(self, step_adapter):
        data = {
            "type": "app_click",
            "step_id": "domains/sap/steps/STEP_CLICK_LOGIN",
            "scope": "sap",
            "target": "domains/sap/inventory/targets/BTN_LOGIN",
            "button": "left",
            "timeout_ms": 7000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, AppClickStep)
        assert step.type == "app_click"
        assert step.scope == "sap"
        assert step.target == "domains/sap/inventory/targets/BTN_LOGIN"
        assert step.button == "left"
        assert step.timeout_ms == 7000

    def test_app_fill_step(self, step_adapter):
        data = {
            "type": "app_fill",
            "step_id": "domains/sap/steps/STEP_FILL_USERNAME",
            "scope": "sap",
            "target": "domains/sap/inventory/targets/INPUT_USERNAME",
            "input_value": "admin_user",
            "clear_first": True,
            "typing_delay_ms": 50,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, AppFillStep)
        assert step.scope == "sap"
        assert step.input_value == "admin_user"
        assert step.clear_first is True
        assert step.typing_delay_ms == 50

    def test_app_step_requires_scope(self, step_adapter):
        # Thiếu scope bắt buộc phải raise ValidationError (Zero Defaults)
        data = {
            "type": "app_click",
            "step_id": "domains/sap/steps/STEP_CLICK_LOGIN",
            "target": "domains/sap/inventory/targets/BTN_LOGIN",
        }
        with pytest.raises(ValidationError) as exc:
            step_adapter.validate_python(data)
        assert "scope" in str(exc.value)

    def test_app_launch_step_with_config(self, step_adapter):
        data = {
            "type": "app_launch",
            "step_id": "domains/sap/steps/STEP_LAUNCH_SAP",
            "launch_config": "domains/sap/inventory/launch_configs/SAP_LOGON",
            "assign_scope": "sap",
            "timeout_ms": 15000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, AppLaunchStep)
        assert (
            step.launch_config == "domains/sap/inventory/launch_configs/SAP_LOGON"
        )
        assert step.assign_scope == "sap"
        assert step.timeout_ms == 15000

        # Kiểm tra alias config_file và scope
        data_alias = {
            "type": "app_launch",
            "step_id": "domains/sap/steps/STEP_LAUNCH_SAP_ALIAS",
            "config_file": "domains/sap/inventory/launch_configs/SAP_LOGON",
            "scope": "sap",
        }
        step_alias = step_adapter.validate_python(data_alias)
        assert step_alias.launch_config == "domains/sap/inventory/launch_configs/SAP_LOGON"
        assert step_alias.assign_scope == "sap"

    def test_app_launch_step_forbids_hardcoded_exe(self, step_adapter):
        # Không được phép hardcode exe_path trực tiếp trong step
        data = {
            "type": "app_launch",
            "step_id": "domains/notepad/steps/STEP_LAUNCH",
            "exe_path": "notepad.exe",
            "args": ["readme.txt"],
            "assign_scope": "notepad",
        }
        with pytest.raises(ValidationError):
            step_adapter.validate_python(data)

    def test_app_launch_step_requires_launch_config(self, step_adapter):
        data = {
            "type": "app_launch",
            "step_id": "domains/notepad/steps/STEP_INVALID",
            "assign_scope": "notepad",
        }
        with pytest.raises(ValidationError) as exc:
            step_adapter.validate_python(data)
        assert "launch_config" in str(exc.value)

    def test_app_launch_step_requires_assign_scope(self, step_adapter):
        data = {
            "type": "app_launch",
            "step_id": "domains/notepad/steps/STEP_INVALID",
            "launch_config": "domains/notepad/launch_configs/NOTEPAD",
        }
        with pytest.raises(ValidationError) as exc:
            step_adapter.validate_python(data)
        assert "assign_scope" in str(exc.value)

    def test_wait_for_window_step(self, step_adapter):
        data = {
            "type": "wait_for_window",
            "step_id": "domains/calc/steps/STEP_WAIT_CALC",
            "assign_scope": "calc_app",
            "title_pattern": "Calculator.*",
            "timeout_ms": 10000,
        }
        step = step_adapter.validate_python(data)
        assert isinstance(step, WaitForWindowStep)
        assert step.assign_scope == "calc_app"
        assert step.title_pattern == "Calculator.*"
        assert step.timeout_ms == 10000

    def test_deprecated_app_steps_are_rejected(self, step_adapter):
        # Các step cũ đã bị xóa bỏ hoàn toàn
        for step_type in ["app_attach", "app_activate", "app_switch_window", "app_switch_tab", "app_close"]:
            with pytest.raises(ValidationError):
                step_adapter.validate_python({
                    "type": step_type,
                    "step_id": f"domains/calc/steps/{step_type}",
                })

    def test_app_wait_for_element_and_extract(self, step_adapter):
        wait_data = {
            "type": "app_wait_for_element",
            "step_id": "domains/sap/steps/STEP_WAIT_GRID",
            "scope": "sap",
            "target": "domains/sap/inventory/targets/DATA_GRID",
            "state": "visible",
        }
        wait_step = step_adapter.validate_python(wait_data)
        assert isinstance(wait_step, AppWaitForElementStep)
        assert wait_step.scope == "sap"
        assert wait_step.state == "visible"

        extract_data = {
            "type": "app_extract",
            "step_id": "domains/sap/steps/STEP_GET_TOTAL",
            "scope": "sap",
            "target": "domains/sap/inventory/targets/LBL_TOTAL",
            "extract_target": "value",
        }
        ext_step = step_adapter.validate_python(extract_data)
        assert isinstance(ext_step, AppExtractStep)
        assert ext_step.scope == "sap"
        assert ext_step.extract_target == "value"

