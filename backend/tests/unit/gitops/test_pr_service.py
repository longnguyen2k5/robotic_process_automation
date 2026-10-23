import tempfile
from pathlib import Path
import pytest

from backend.app.domains.gitops.application.branch_service import BranchService
from backend.app.domains.gitops.application.commit_service import CommitService
from backend.app.domains.gitops.application.pr_service import PullRequestService
from backend.app.domains.gitops.domain.exceptions import (
    GitOpsPermissionError,
    PRAlreadyReviewedError,
)
from backend.app.domains.gitops.domain.models import (
    CreatePRRequest,
    PRStatus,
    ReviewPRRequest,
    StudioFileChangeItem,
)
from backend.app.domains.gitops.infrastructure.git_client import GitClient


@pytest.fixture
def pr_service():
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir) / "test_repo"
        client = GitClient(repo_path)
        branch_service = BranchService(git_client=client)
        commit_service = CommitService(git_client=client)
        service = PullRequestService(
            repo_path=repo_path,
            git_client=client,
            branch_service=branch_service,
            commit_service=commit_service,
        )
        yield service


def test_create_pull_request_flow(pr_service):
    req = CreatePRRequest(
        title="Add Transfer Money Flow",
        description="Implements RPA transfer money blueprint",
        author="john_doe",
        role="developer",
        files=[
            StudioFileChangeItem(
                extension=".yaml",
                content={
                    "blueprint_id": "blueprints/transfer_bp",
                    "classification": {
                        "department": "FINANCE",
                        "sensitivity_level": "HIGH",
                    },
                    "actions": {
                        "process": [
                            {
                                "name": "transfer_step",
                                "action_id": "actions/transfer",
                            }
                        ]
                    },
                },
            )
        ],
    )
    
    pr = pr_service.create_pull_request(req)
    assert pr.id == 1
    assert pr.title == "Add Transfer Money Flow"
    assert pr.status == PRStatus.OPEN
    assert pr.source_branch.startswith("feature/johndoe_")
    
    # List PRs
    prs = pr_service.list_prs()
    assert len(prs) == 1
    assert prs[0].id == 1
    
    # Get diff
    diff_data = pr_service.get_pr_diff(pr.id)
    assert "transfer_bp.yaml" in diff_data["raw_diff"]


def test_review_pull_request_approve_and_merge(pr_service):
    req = CreatePRRequest(
        title="Add Report Action",
        author="alice",
        files=[
            StudioFileChangeItem(
                extension=".yaml",
                content={
                    "action_id": "actions/generate_report",
                    "steps": [
                        {"step_order": 1, "step_id": "steps/export_excel.json"}
                    ],
                },
            )
        ],
    )
    pr = pr_service.create_pull_request(req)
    
    # Non-lead reviewer cannot approve
    with pytest.raises(GitOpsPermissionError):
        pr_service.review_pull_request(
            pr.id,
            ReviewPRRequest(
                action="approve",
                reviewer="bob",
                reviewer_role="operator",
            ),
        )
        
    # Lead reviewer approves
    reviewed_pr = pr_service.review_pull_request(
        pr.id,
        ReviewPRRequest(
            action="approve",
            reviewer="carol",
            reviewer_role="lead_reviewer",
            comment="LGTM!",
        ),
    )
    
    assert reviewed_pr.status == PRStatus.MERGED
    assert reviewed_pr.reviewed_by == "carol"
    assert reviewed_pr.merge_commit_sha is not None
    
    # Main now has the file!
    content = pr_service.git_client.show_file("main", "actions/generate_report.yaml")
    assert "action_id: actions/generate_report" in content


def test_review_pull_request_reject(pr_service):
    req = CreatePRRequest(
        title="Flawed Feature",
        author="hacker",
        files=[
            StudioFileChangeItem(
                extension=".yaml",
                content={
                    "action_id": "actions/bad",
                    "steps": [
                        {"step_order": 1, "step_id": "steps/bad_step.json"}
                    ],
                },
            )
        ],
    )
    pr = pr_service.create_pull_request(req)
    
    rejected_pr = pr_service.review_pull_request(
        pr.id,
        ReviewPRRequest(
            action="reject",
            reviewer="security_lead",
            reviewer_role="lead_reviewer",
            comment="Security issue detected",
        ),
    )
    
    assert rejected_pr.status == PRStatus.REJECTED
    assert rejected_pr.review_comment == "Security issue detected"
    
    # Cannot review again
    with pytest.raises(PRAlreadyReviewedError):
        pr_service.review_pull_request(
            pr.id,
            ReviewPRRequest(
                action="approve",
                reviewer="admin",
                reviewer_role="admin",
            ),
        )


def test_create_pull_request_fails_on_invalid_step_name_or_injection(pr_service):
    from backend.app.domains.gitops.domain.exceptions import SchemaValidationError

    # 1. Tên bước vi phạm quy tắc định danh Python
    invalid_step_name_req = CreatePRRequest(
        title="Invalid Step Name PR",
        author="dev1",
        files=[
            StudioFileChangeItem(
                extension=".yaml",
                content={
                    "blueprint_id": "blueprints/invalid_bp",
                    "classification": {"department": "OPS", "sensitivity_level": "LOW"},
                    "actions": {
                        "process": [
                            {"name": "invalid-step-name", "action_id": "actions/test"}
                        ]
                    },
                },
            )
        ],
    )
    with pytest.raises(SchemaValidationError) as exc1:
        pr_service.create_pull_request(invalid_step_name_req)
    assert "không phải là tên biến Python hợp lệ" in str(exc1.value)

    # 2. Command injection trong biểu thức condition
    injection_req = CreatePRRequest(
        title="Injection PR",
        author="malicious",
        files=[
            StudioFileChangeItem(
                extension=".yaml",
                content={
                    "blueprint_id": "blueprints/injection_bp",
                    "classification": {"department": "OPS", "sensitivity_level": "LOW"},
                    "actions": {
                        "process": [
                            {
                                "name": "valid_step",
                                "action_id": "actions/test",
                                "when": ["__import__('os').system('rm -rf /')"],
                            }
                        ]
                    },
                },
            )
        ],
    )
    with pytest.raises(SchemaValidationError) as exc2:
        pr_service.create_pull_request(injection_req)
    assert "CẢNH BÁO BẢO MẬT" in str(exc2.value)


def test_create_pr_ensures_timestamp_and_resets_stale_branch(pr_service):
    # 1. PR với static branch_name không có timestamp -> tự động bổ sung timestamp
    req1 = CreatePRRequest(
        title="First PR",
        author="alice",
        branch_name="feature/my_feature",
        files=[
            StudioFileChangeItem(
                extension=".yaml",
                content={
                    "action_id": "actions/first_action",
                    "steps": [{"step_order": 1, "step_id": "steps/step_1.json"}],
                },
            )
        ],
    )
    pr1 = pr_service.create_pull_request(req1)
    assert pr1.source_branch.startswith("feature/my_feature_")

    # 2. Tạo nhánh cũ trực tiếp (mô phỏng nhánh zombie từ PR đã reject hoặc thao tác cũ)
    stale_branch = "feature/stale_branch_123456789"
    pr_service.git_client.create_branch(stale_branch, base_branch="main")
    assert pr_service.git_client.branch_exists(stale_branch)

    # 3. Tạo PR mới trỏ vào stale_branch này -> hệ thống phải tự động reset/tái tạo fresh từ main
    req2 = CreatePRRequest(
        title="Second PR",
        author="bob",
        branch_name=stale_branch,
        files=[
            StudioFileChangeItem(
                extension=".yaml",
                content={
                    "action_id": "actions/second_action",
                    "steps": [{"step_order": 1, "step_id": "steps/step_2.json"}],
                },
            )
        ],
    )
    pr2 = pr_service.create_pull_request(req2)
    assert pr2.source_branch == stale_branch
    assert pr_service.git_client.branch_exists(stale_branch)


