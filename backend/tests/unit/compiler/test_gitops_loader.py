import json

import pytest
import yaml
from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
    ParsedBlueprintDTO,
)
from backend.app.domains.compiler.infrastructure.gitops_loader import (
    GitOpsLoader,
)


@pytest.fixture
def mock_gitops_repo(tmp_path):
    """
    Tạo cấu trúc thư mục repo GitOps giả lập với Blueprints, Actions, Steps
    dựa trên luồng đặt hàng Pizza Express từ sample_page.html
    """
    blueprints_dir = tmp_path / "blueprints"
    actions_dir = tmp_path / "actions"
    steps_dir = tmp_path / "steps"

    blueprints_dir.mkdir(parents=True, exist_ok=True)
    actions_dir.mkdir(parents=True, exist_ok=True)
    steps_dir.mkdir(parents=True, exist_ok=True)

    # 1. Tạo các Step YAML
    goto_step = {
        "type": "goto",
        "step_id": "step_goto_pizza",
        "description": "Go to Pizza Express site",
        "target_url": "{{ target_url }}",
    }
    with open(steps_dir / "step_goto.yaml", "w", encoding="utf-8") as f:
        yaml.dump(goto_step, f)

    fill_name_step = {
        "type": "fill",
        "step_id": "step_fill_customer_name",
        "target": {
            "dom": {
                "target": {
                    "physical": {
                        "tag_name": "input",
                        "stable_attributes": {"placeholder": "Enter full name"},
                    }
                }
            }
        },
        "input_value": "{{ name }}",
    }
    with open(steps_dir / "step_fill_name.yaml", "w", encoding="utf-8") as f:
        yaml.dump(fill_name_step, f)

    click_submit_step = {
        "type": "click",
        "step_id": "step_click_submit",
        "target": {
            "dom": {
                "target": {
                    "physical": {
                        "tag_name": "button",
                        "stable_attributes": {"class": "btn-submit-action"},
                    },
                    "text": {"exact_match": "Submit order"},
                }
            }
        },
    }
    with open(steps_dir / "step_click_submit.yaml", "w", encoding="utf-8") as f:
        yaml.dump(click_submit_step, f)

    copy_promo_step = {
        "type": "clipboard",
        "step_id": "step_copy_promo",
        "mode": "write",
        "text_value": "PIZZA50",
    }
    with open(steps_dir / "step_copy_promo.yaml", "w", encoding="utf-8") as f:
        yaml.dump(copy_promo_step, f)

    rollback_step = {
        "type": "click",
        "step_id": "step_cancel_order",
        "target": {
            "dom": {
                "target": {
                    "physical": {"tag_name": "button"},
                    "text": {"exact_match": "Cancel"},
                }
            }
        },
    }
    with open(steps_dir / "step_cancel.yaml", "w", encoding="utf-8") as f:
        yaml.dump(rollback_step, f)

    # 2. Tạo Action YAML
    action_init = {
        "action_id": "actions/ACT_NAVIGATE",
        "description": "Navigate to pizza portal",
        "steps": [
            {
                "step_order": 1,
                "step_id": "steps/step_goto.yaml",
                "with": {"target_url": "https://pizza.example.com"},
            }
        ],
    }
    with open(actions_dir / "ACT_NAVIGATE.yaml", "w", encoding="utf-8") as f:
        yaml.dump(action_init, f)

    action_submit = {
        "action_id": "actions/ACT_SUBMIT_ORDER",
        "description": "Fill customer and submit order",
        "steps": [
            {
                "step_order": 1,
                "step_id": "steps/step_fill_name.yaml",
                "with": {"name": "{{ inputs.customer_name }}"},
            },
            {
                "step_order": 2,
                "step_id": "steps/step_click_submit.yaml",
                "is_commit": True,
            },
        ],
    }
    with open(actions_dir / "ACT_SUBMIT_ORDER.yaml", "w", encoding="utf-8") as f:
        yaml.dump(action_submit, f)

    action_cancel = {
        "action_id": "actions/ACT_CANCEL",
        "description": "Compensate cancel action",
        "steps": [
            {
                "step_order": 1,
                "step_id": "steps/step_cancel.yaml",
            }
        ],
    }
    with open(actions_dir / "ACT_CANCEL.yaml", "w", encoding="utf-8") as f:
        yaml.dump(action_cancel, f)

    action_with_clipboard = {
        "action_id": "actions/ACT_APPLY_PROMO",
        "steps": [
            {
                "step_order": 1,
                "step_id": "steps/step_copy_promo.yaml",
            }
        ],
    }
    with open(actions_dir / "ACT_APPLY_PROMO.yaml", "w", encoding="utf-8") as f:
        yaml.dump(action_with_clipboard, f)

    # 3. Tạo Blueprint YAML
    blueprint_content = {
        "blueprint_id": "blueprints/BP_PIZZA_CHECKOUT",
        "description": "Checkout Pizza blueprint",
        "inputs": ["customer_name"],
        "outputs": ["order_status"],
        "classification": {
            "department": "SALES",
            "sensitivity_level": "LOW",
        },
        "options": {
            "max_retries": 1,
            "global_timeout_ms": 30000,
        },
        "actions": {
            "init": [
                {
                    "name": "init_nav",
                    "action_id": "actions/ACT_NAVIGATE",
                }
            ],
            "process": [
                {
                    "name": "submit_order",
                    "action_id": "actions/ACT_SUBMIT_ORDER",
                    "stage": 1,
                    "data_mapping": {"customer_name": "{{ inputs.customer_name }}"},
                    "on_error": {"business_error": "ROLLBACK"},
                    "compensate": {
                        "name": "cancel_comp",
                        "action_id": "actions/ACT_CANCEL",
                    },
                }
            ],
            "end": [],
        },
        "assertions": [
            {
                "that": ["outputs.submit_order.id != None"],
                "fail_msg": "Order submission failed",
            }
        ],
    }
    with open(blueprints_dir / "BP_PIZZA_CHECKOUT.yaml", "w", encoding="utf-8") as f:
        yaml.dump(blueprint_content, f)

    return tmp_path


class TestGitOpsLoader:
    def test_resolve_file_path_direct_and_suffix(self, mock_gitops_repo):
        loader = GitOpsLoader(str(mock_gitops_repo))

        # Khuyết đuôi .yaml -> tự động tìm .yaml
        p1 = loader._resolve_file_path("actions/ACT_NAVIGATE")
        assert p1.exists()
        assert p1.suffix == ".yaml"

        # Có sẵn đuôi .yaml
        p2 = loader._resolve_file_path("steps/step_goto.yaml")
        assert p2.exists()
        assert p2.suffix == ".yaml"

        # Chặn đuôi .json và cấm các đuôi khác
        with pytest.raises(ValueError) as exc1:
            loader._resolve_file_path("steps/step_goto.json")
        assert "Tất cả file kịch bản trong GitOps bắt buộc phải có đuôi .yaml hoặc .yml" in str(exc1.value)

        with pytest.raises(ValueError) as exc2:
            loader._resolve_file_path("steps/step_goto.txt")
        assert "Tất cả file kịch bản trong GitOps bắt buộc phải có đuôi .yaml hoặc .yml" in str(exc2.value)

    def test_resolve_file_path_not_found_raises_error(self, mock_gitops_repo):
        loader = GitOpsLoader(str(mock_gitops_repo))
        with pytest.raises(FileNotFoundError):
            loader._resolve_file_path("non_existent/file", default_suffix=".yaml")

    def test_parse_action(self, mock_gitops_repo):
        loader = GitOpsLoader(str(mock_gitops_repo))
        parsed_action = loader.parse_action("actions/ACT_SUBMIT_ORDER")

        assert parsed_action.action_id == "actions/ACT_SUBMIT_ORDER"
        assert len(parsed_action.steps) == 2
        assert parsed_action.steps[0].step_order == 1
        assert parsed_action.steps[0].raw_step_dict["type"] == "fill"
        assert parsed_action.steps[1].is_commit is True

    def test_parse_blueprint_full_flow(self, mock_gitops_repo):
        loader = GitOpsLoader(str(mock_gitops_repo))
        parsed_bp = loader.parse_blueprint("blueprints/BP_PIZZA_CHECKOUT")

        assert isinstance(parsed_bp, ParsedBlueprintDTO)
        assert parsed_bp.blueprint_id == "blueprints/BP_PIZZA_CHECKOUT"
        assert len(parsed_bp.init_nodes) == 1
        assert parsed_bp.init_nodes[0].name == "init_nav"
        assert parsed_bp.init_nodes[0].action_id == "actions/ACT_NAVIGATE"

        assert len(parsed_bp.process_nodes) == 1
        assert parsed_bp.process_nodes[0].name == "submit_order"
        assert parsed_bp.process_nodes[0].compensation_node is not None
        assert (
            parsed_bp.process_nodes[0].compensation_node.action_id
            == "actions/ACT_CANCEL"
        )
        assert parsed_bp.process_nodes[0].on_error.business_error == "ROLLBACK"

        assert len(parsed_bp.assertions) == 1
        assert parsed_bp.assertions[0].that == ["outputs.submit_order.id != None"]
        assert parsed_bp.assertions[0].fail_msg == "Order submission failed"

    def test_determine_clipboard_requirement(self, mock_gitops_repo):
        loader = GitOpsLoader(str(mock_gitops_repo))

        # Blueprint không có clipboard
        bp_no_clip = loader.parse_blueprint("blueprints/BP_PIZZA_CHECKOUT")
        assert bp_no_clip.system_classification.requires_clipboard is False

        # Thêm action clipboard vào blueprint
        blueprints_dir = mock_gitops_repo / "blueprints"
        bp_clip_content = {
            "blueprint_id": "blueprints/BP_CLIPBOARD",
            "classification": {"department": "GENERAL", "sensitivity_level": "LOW"},
            "actions": {
                "process": [
                    {
                        "name": "apply_promo",
                        "action_id": "actions/ACT_APPLY_PROMO",
                    }
                ]
            },
        }
        with open(blueprints_dir / "BP_CLIPBOARD.yaml", "w", encoding="utf-8") as f:
            yaml.dump(bp_clip_content, f)

        bp_with_clip = loader.parse_blueprint("blueprints/BP_CLIPBOARD")
        assert bp_with_clip.system_classification.requires_clipboard is True

    def test_check_cyclic_fallbacks_detects_cycle(self, mock_gitops_repo):
        loader = GitOpsLoader(str(mock_gitops_repo))
        blueprints_dir = mock_gitops_repo / "blueprints"

        # Tạo chu trình: BP_A -> BP_B -> BP_A
        bp_a = {
            "blueprint_id": "blueprints/BP_A",
            "fallback_blueprint_id": "blueprints/BP_B",
            "classification": {"department": "IT", "sensitivity_level": "LOW"},
            "actions": {
                "process": [{"name": "init", "action_id": "actions/ACT_NAVIGATE"}]
            },
        }
        bp_b = {
            "blueprint_id": "blueprints/BP_B",
            "fallback_blueprint_id": "blueprints/BP_A",
            "classification": {"department": "IT", "sensitivity_level": "LOW"},
            "actions": {
                "process": [{"name": "init", "action_id": "actions/ACT_NAVIGATE"}]
            },
        }
        with open(blueprints_dir / "BP_A.yaml", "w", encoding="utf-8") as f:
            yaml.dump(bp_a, f)
        with open(blueprints_dir / "BP_B.yaml", "w", encoding="utf-8") as f:
            yaml.dump(bp_b, f)

        with pytest.raises(ValueError) as exc:
            loader.check_cyclic_fallbacks("blueprints/BP_A")
        assert "Cyclic fallback detected" in str(exc.value)
        assert "blueprints/BP_A -> blueprints/BP_B -> blueprints/BP_A" in str(exc.value)

    def test_recursive_inventory_loading(self, mock_gitops_repo):
        loader = GitOpsLoader(str(mock_gitops_repo))

        # 1. Tạo inventory target và launch config
        inv_targets = mock_gitops_repo / "inventory" / "targets"
        inv_launch = mock_gitops_repo / "inventory" / "launch_configs"
        inv_targets.mkdir(parents=True, exist_ok=True)
        inv_launch.mkdir(parents=True, exist_ok=True)

        target_content = {
            "target_id": "inventory/targets/BTN_SUBMIT",
            "name": "Submit Button",
            "protocol": {
                "engine": "uia",
                "path": [
                    {"name": "Main Window", "control_type": "Window"},
                    {"automation_id": "btn_{{ inputs.btn_id }}", "control_type": "Button"},
                ],
            },
        }
        with open(inv_targets / "BTN_SUBMIT.yaml", "w", encoding="utf-8") as f:
            yaml.dump(target_content, f)

        launch_content = {
            "command": ["saplogon.exe"],
            "args": ["/client={{ inputs.client }}"],
            "working_dir": "C:/Program Files/SAP",
        }
        with open(inv_launch / "SAP_LOGON.yaml", "w", encoding="utf-8") as f:
            yaml.dump(launch_content, f)

        # 2. Tạo App steps
        steps_dir = mock_gitops_repo / "steps"
        step_launch = {
            "type": "app_launch",
            "step_id": "steps/step_launch_sap",
            "launch_config": "inventory/launch_configs/SAP_LOGON",
        }
        with open(steps_dir / "step_launch_sap.yaml", "w", encoding="utf-8") as f:
            yaml.dump(step_launch, f)

        step_click = {
            "type": "app_click",
            "step_id": "steps/step_click_btn",
            "target": "inventory/targets/BTN_SUBMIT",
        }
        with open(steps_dir / "step_click_btn.yaml", "w", encoding="utf-8") as f:
            yaml.dump(step_click, f)

        # 3. Tạo Action
        actions_dir = mock_gitops_repo / "actions"
        action_content = {
            "action_id": "actions/ACT_APP_FLOW",
            "description": "App automation flow",
            "steps": [
                {"step_order": 1, "step_id": "steps/step_launch_sap"},
                {"step_order": 2, "step_id": "steps/step_click_btn"},
            ],
        }
        with open(actions_dir / "ACT_APP_FLOW.yaml", "w", encoding="utf-8") as f:
            yaml.dump(action_content, f)

        parsed_action = loader.parse_action("actions/ACT_APP_FLOW")
        assert len(parsed_action.steps) == 2

        # Step 1: launch config loaded recursively
        s1 = parsed_action.steps[0]
        assert s1.raw_launch_config_dict is not None
        assert s1.raw_launch_config_dict["command"] == ["saplogon.exe"]
        assert s1.raw_launch_config_dict["args"] == ["/client={{ inputs.client }}"]

        # Step 2: target loaded recursively
        s2 = parsed_action.steps[1]
        assert s2.raw_target_dict is not None
        assert s2.raw_target_dict["target_id"] == "inventory/targets/BTN_SUBMIT"
        assert s2.raw_target_dict["protocol"]["path"][1]["automation_id"] == "btn_{{ inputs.btn_id }}"

