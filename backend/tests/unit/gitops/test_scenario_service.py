import json
import tempfile
from pathlib import Path

import pytest
import yaml
from backend.app.domains.gitops.application.branch_service import BranchService
from backend.app.domains.gitops.application.commit_service import CommitService
from backend.app.domains.gitops.application.dependency_index_service import (
    DependencyIndexService,
)
from backend.app.domains.gitops.application.pr_service import PullRequestService
from backend.app.domains.gitops.application.scenario_service import (
    DependencyConflictError,
    ScenarioService,
)
from backend.app.domains.gitops.domain.models import PRStatus
from backend.app.domains.gitops.infrastructure.git_client import GitClient
from backend.app.infrastructure.database.base_model import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def test_env():
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir) / "test_gitops"
        repo_path.mkdir(parents=True, exist_ok=True)
        git_client = GitClient(repo_path)
        branch_service = BranchService(git_client=git_client)
        commit_service = CommitService(git_client=git_client)
        pr_service = PullRequestService(
            repo_path=repo_path,
            git_client=git_client,
            branch_service=branch_service,
            commit_service=commit_service,
        )

        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=engine)
        Session = sessionmaker(bind=engine)
        db = Session()

        yield {
            "repo_path": repo_path,
            "git_client": git_client,
            "pr_service": pr_service,
            "db": db,
        }
        db.close()


def test_save_and_list_blueprints(test_env):
    repo_path = test_env["repo_path"]
    db = test_env["db"]

    bp_content = """
blueprint_id: domains/pizza/blueprints/ORDER
description: "Quy trình đặt pizza"
classification:
  department: "SALES"
  sensitivity_level: "LOW"
inputs:
  - customer_name
outputs:
  - order_id
fallback_blueprint_id: domains/pizza/blueprints/FALLBACK_ORDER
actions:
  init:
    - name: "init_step"
      action_id: actions/init
  process:
    - name: "order_step"
      action_id: domains/pizza/actions/FILL_FORM
      stage: 1
    - name: "pay_step"
      action_id: actions/payment
      stage: 2
"""
    # 1. Lưu file thành công
    res = ScenarioService.save_scenario_file(
        repo_path=repo_path,
        rel_path="domains/pizza/blueprints/ORDER.yaml",
        content=bp_content,
        is_new=True,
        db=db,
    )
    assert res["status"] == "success"
    assert res["id"] == "domains/pizza/blueprints/ORDER"

    # 2. Liệt kê blueprints
    bps = ScenarioService.list_blueprints(repo_path, db)
    assert len(bps) == 1
    bp = bps[0]
    assert bp["blueprint_id"] == "domains/pizza/blueprints/ORDER"
    assert bp["domain"] == "pizza"
    assert bp["actions_summary"]["total_actions"] == 3
    assert len(bp["actions_summary"]["init"]) == 1
    assert len(bp["actions_summary"]["process"]) == 2


def test_save_rejects_id_mismatch(test_env):
    repo_path = test_env["repo_path"]
    db = test_env["db"]

    wrong_id_content = """
action_id: domains/pizza/actions/WRONG_ID
description: "Mismatched ID"
steps:
  - step_order: 1
    step_id: steps/test.json
"""
    with pytest.raises(ValueError) as exc:
        ScenarioService.save_scenario_file(
            repo_path=repo_path,
            rel_path="domains/pizza/actions/CORRECT_NAME.yaml",
            content=wrong_id_content,
            is_new=True,
            db=db,
        )
    assert "LỖI ĐỊNH DANH" in str(exc.value)
    assert "WRONG_ID" in str(exc.value)


def test_delete_step_and_action_blocked_by_callers(test_env):
    repo_path = test_env["repo_path"]
    db = test_env["db"]

    # 1. Tạo Step
    step_file = repo_path / "domains" / "pizza" / "steps" / "STEP_CLICK.json"
    step_file.parent.mkdir(parents=True, exist_ok=True)
    step_file.write_text(
        json.dumps(
            {
                "type": "click",
                "step_id": "domains/pizza/steps/STEP_CLICK",
                "target": {"dom": {"target": {"physical": {"tag_name": "button"}}}},
            }
        ),
        encoding="utf-8",
    )

    # 2. Tạo Action gọi Step trên
    act_file = repo_path / "domains" / "pizza" / "actions" / "ACT_ORDER.yaml"
    act_file.parent.mkdir(parents=True, exist_ok=True)
    act_file.write_text(
        """
action_id: domains/pizza/actions/ACT_ORDER
steps:
  - step_order: 1
    step_id: domains/pizza/steps/STEP_CLICK
""",
        encoding="utf-8",
    )

    # Index liên kết Action -> Step
    DependencyIndexService.reindex_caller(
        db,
        caller_id="domains/pizza/actions/ACT_ORDER",
        caller_type="ACTION",
        callees=[("domains/pizza/steps/STEP_CLICK", "STEP")],
    )
    db.commit()

    # Thử xóa Step -> Bị chặn vì Action ACT_ORDER đang gọi nó!
    with pytest.raises(DependencyConflictError) as exc:
        ScenarioService.delete_scenario_file(
            repo_path=repo_path,
            rel_path="domains/pizza/steps/STEP_CLICK.json",
            db=db,
        )
    assert "CHẶN XÓA FAIL-FAST" in str(exc.value)
    assert "domains/pizza/actions/ACT_ORDER" in exc.value.callers


def test_delete_blueprint_blocked_when_used_as_fallback(test_env):
    repo_path = test_env["repo_path"]
    db = test_env["db"]

    # Tạo Blueprint Fallback
    fb_file = repo_path / "domains" / "pizza" / "blueprints" / "FALLBACK_ORDER.yaml"
    fb_file.parent.mkdir(parents=True, exist_ok=True)
    fb_file.write_text(
        """
blueprint_id: domains/pizza/blueprints/FALLBACK_ORDER
classification:
  department: "OPS"
  sensitivity_level: "LOW"
actions:
  process:
    - name: "fallback_step"
      action_id: actions/log
""",
        encoding="utf-8",
    )

    # Đăng ký Blueprint A trỏ tới Blueprint Fallback
    DependencyIndexService.reindex_caller(
        db,
        caller_id="domains/pizza/blueprints/MAIN_ORDER",
        caller_type="BLUEPRINT",
        callees=[
            ("domains/pizza/blueprints/FALLBACK_ORDER", "BLUEPRINT"),
        ],
    )
    db.commit()

    # Thử xóa Blueprint Fallback -> Bị chặn vì Blueprint MAIN_ORDER đang dùng nó làm fallback!
    with pytest.raises(DependencyConflictError) as exc:
        ScenarioService.delete_scenario_file(
            repo_path=repo_path,
            rel_path="domains/pizza/blueprints/FALLBACK_ORDER.yaml",
            db=db,
        )
    assert "CHẶN XÓA FAIL-FAST" in str(exc.value)
    assert "domains/pizza/blueprints/MAIN_ORDER" in exc.value.callers


def test_revert_scenario_via_pull_request(test_env):
    repo_path = test_env["repo_path"]
    git_client = test_env["git_client"]
    pr_service = test_env["pr_service"]

    # 1. Commit Version 1
    v1_content = """action_id: domains/pizza/actions/DEMO
description: "Version 1"
steps:
  - step_order: 1
    step_id: steps/v1.json
"""
    file_path = repo_path / "domains" / "pizza" / "actions" / "DEMO.yaml"
    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(v1_content, encoding="utf-8")

    git_client._run_git(["add", "domains/pizza/actions/DEMO.yaml"])
    res1 = git_client._run_git(
        [
            "-c", "user.name=Dev",
            "-c", "user.email=dev@test.com",
            "commit", "-m", "Add demo action v1",
        ]
    )
    v1_sha = git_client._run_git(["rev-parse", "HEAD"]).stdout.strip()

    # 2. Commit Version 2
    v2_content = """action_id: domains/pizza/actions/DEMO
description: "Version 2 - Updated"
steps:
  - step_order: 1
    step_id: steps/v2.json
"""
    file_path.write_text(v2_content, encoding="utf-8")
    git_client._run_git(["add", "domains/pizza/actions/DEMO.yaml"])
    git_client._run_git(
        [
            "-c", "user.name=Dev",
            "-c", "user.email=dev@test.com",
            "commit", "-m", "Update demo action to v2",
        ]
    )

    # 3. Xem lịch sử commit của file
    history = ScenarioService.get_scenario_history(
        git_client=git_client,
        rel_path="domains/pizza/actions/DEMO.yaml",
    )
    assert len(history) >= 2
    messages = [h["message"] for h in history]
    assert "Update demo action to v2" in messages
    assert "Add demo action v1" in messages

    # 4. Revert về v1 thông qua Pull Request
    pr_dict = ScenarioService.revert_scenario_via_pr(
        git_client=git_client,
        pr_service=pr_service,
        rel_path="domains/pizza/actions/DEMO.yaml",
        commit_sha=v1_sha,
        author="alice",
        comment="Rollback due to bug in v2",
    )

    assert pr_dict["id"] is not None
    assert pr_dict["status"] == PRStatus.OPEN.value
    assert pr_dict["author"] == "alice"
    assert "Revert" in pr_dict["title"]
    assert pr_dict["source_branch"].startswith("feature/alice_")


def test_save_and_list_inventory_targets_and_launch_configs(test_env):
    repo_path = test_env["repo_path"]
    db = test_env["db"]

    # 1. Lưu Web Target
    web_target_yaml = """
target_id: domains/pizza/inventory/targets/BTN_SUBMIT
name: "Nút Đặt Hàng"
description: "Submit Order Button"
dom:
  target:
    physical:
      tag_name: "button"
"""
    res1 = ScenarioService.save_scenario_file(
        repo_path=repo_path,
        rel_path="domains/pizza/inventory/targets/BTN_SUBMIT.yaml",
        content=web_target_yaml,
        is_new=True,
        db=db,
    )
    assert res1["status"] == "success"

    # 2. Lưu App Launch Config
    launch_cfg_yaml = """
config_id: domains/sap/inventory/launch_configs/SAP_LOGON
command:
  - "saplogon.exe"
args:
  - "/client=100"
"""
    res2 = ScenarioService.save_scenario_file(
        repo_path=repo_path,
        rel_path="domains/sap/inventory/launch_configs/SAP_LOGON.yaml",
        content=launch_cfg_yaml,
        is_new=True,
        db=db,
    )
    assert res2["status"] == "success"

    # 3. Liệt kê inventory
    items = ScenarioService.list_inventory(repo_path, db)
    assert len(items) == 2

    types = {item["type"] for item in items}
    assert "TARGET_WEB" in types
    assert "LAUNCH_CONFIG" in types

    # Filter theo domain
    pizza_items = ScenarioService.list_inventory(repo_path, db, domain_filter="pizza")
    assert len(pizza_items) == 1
    assert pizza_items[0]["item_id"] == "domains/pizza/inventory/targets/BTN_SUBMIT"

    # Filter theo type
    launch_items = ScenarioService.list_inventory(repo_path, db, item_type="LAUNCH_CONFIG")
    assert len(launch_items) == 1
    assert launch_items[0]["item_id"] == "domains/sap/inventory/launch_configs/SAP_LOGON"


def test_delete_inventory_target_blocked_by_caller_step(test_env):
    repo_path = test_env["repo_path"]
    db = test_env["db"]

    # 1. Tạo file target
    web_target_yaml = """
target_id: domains/pizza/inventory/targets/BTN_SUBMIT
dom:
  target:
    physical:
      tag_name: "button"
"""
    ScenarioService.save_scenario_file(
        repo_path=repo_path,
        rel_path="domains/pizza/inventory/targets/BTN_SUBMIT.yaml",
        content=web_target_yaml,
        is_new=True,
        db=db,
    )

    # 2. Giả lập một Step tham chiếu target này
    DependencyIndexService.reindex_caller(
        db=db,
        caller_id="domains/pizza/steps/STEP_CLICK_SUBMIT",
        caller_type="STEP",
        callees=[("domains/pizza/inventory/targets/BTN_SUBMIT", "TARGET")],
    )
    db.commit()

    # 3. Thử xóa Target -> Phải bị chặn bởi DependencyConflictError
    with pytest.raises(DependencyConflictError) as exc:
        ScenarioService.delete_scenario_file(
            repo_path=repo_path,
            rel_path="domains/pizza/inventory/targets/BTN_SUBMIT.yaml",
            db=db,
        )

    assert "CHẶN XÓA FAIL-FAST" in str(exc.value)
    assert "domains/pizza/steps/STEP_CLICK_SUBMIT" in exc.value.callers
