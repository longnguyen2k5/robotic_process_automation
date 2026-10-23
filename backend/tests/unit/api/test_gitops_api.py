from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock, patch
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.app.api.dependencies.gitops import (
    get_branch_service,
    get_commit_service,
    get_pr_service,
)
from backend.app.api.v1.api_router import api_v1_router
from backend.app.domains.gitops.domain.exceptions import (
    GitOpsPermissionError,
    PRNotFoundError,
    ProtectedBranchError,
)
from backend.app.domains.gitops.domain.models import (
    BranchInfo,
    PRStatus,
    PullRequest,
)


@pytest.fixture
def mock_branch_service():
    return MagicMock()


@pytest.fixture
def mock_pr_service():
    return MagicMock()


@pytest.fixture
def mock_commit_service():
    return MagicMock()


@pytest.fixture
def client(mock_branch_service, mock_pr_service, mock_commit_service):
    test_app = FastAPI()
    test_app.include_router(api_v1_router)
    test_app.dependency_overrides[get_branch_service] = lambda: mock_branch_service
    test_app.dependency_overrides[get_pr_service] = lambda: mock_pr_service
    test_app.dependency_overrides[get_commit_service] = lambda: mock_commit_service
    with TestClient(test_app) as test_client:
        yield test_client


def test_list_branches(client, mock_branch_service):
    mock_branch_service.list_branches.return_value = [
        BranchInfo(name="main", commit_sha="sha_main_123", is_protected=True),
        BranchInfo(name="feature/login", commit_sha="sha_feat_456", is_protected=False),
    ]

    response = client.get("/api/v1/gitops/branches")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["name"] == "main"
    assert data[0]["is_protected"] is True


def test_create_branch(client, mock_branch_service):
    mock_branch_service.create_feature_branch.return_value = BranchInfo(
        name="feature/payment",
        commit_sha="sha_pay_789",
        is_protected=False,
    )

    payload = {"branch_name": "feature/payment", "base_branch": "main"}
    response = client.post("/api/v1/gitops/branches", json=payload)
    assert response.status_code == 201
    assert response.json()["name"] == "feature/payment"


def test_create_branch_protected_violation(client, mock_branch_service):
    mock_branch_service.create_feature_branch.side_effect = ProtectedBranchError("Cannot overwrite main")

    payload = {"branch_name": "main", "base_branch": "main"}
    response = client.post("/api/v1/gitops/branches", json=payload)
    assert response.status_code == 400


def test_list_prs(client, mock_pr_service):
    now = datetime.now()
    mock_pr_service.list_prs.return_value = [
        PullRequest(
            id=1,
            title="Add Order Blueprint",
            source_branch="feature/order",
            target_branch="main",
            author="dev1",
            status=PRStatus.OPEN,
            created_at=now,
            updated_at=now,
        )
    ]

    response = client.get("/api/v1/gitops/prs")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == 1
    assert data[0]["status"] == "OPEN"


def test_create_pr(client, mock_pr_service):
    now = datetime.now()
    mock_pr_service.create_pull_request.return_value = PullRequest(
        id=2,
        title="Update Login Action",
        source_branch="feature/login_fix",
        target_branch="main",
        author="dev2",
        status=PRStatus.OPEN,
        created_at=now,
        updated_at=now,
        files_changed=["actions/login.yaml"],
    )

    payload = {
        "title": "Update Login Action",
        "description": "Fix button selector",
        "author": "dev2",
        "role": "developer",
        "files": [
            {
                "extension": ".yaml",
                "content": "action_id: actions/login.yaml\nsteps: []",
                "change_type": "modify",
            }
        ],
    }

    response = client.post("/api/v1/gitops/prs", json=payload)
    assert response.status_code == 201
    assert response.json()["id"] == 2


def test_review_pr_approve(client, mock_pr_service):
    now = datetime.now()
    mock_pr_service.review_pull_request.return_value = PullRequest(
        id=1,
        title="Add Order Blueprint",
        source_branch="feature/order",
        target_branch="main",
        author="dev1",
        status=PRStatus.MERGED,
        created_at=now,
        updated_at=now,
        reviewed_by="admin_user",
        merge_commit_sha="merge_sha_123",
    )

    payload = {
        "action": "approve",
        "reviewer": "admin_user",
        "reviewer_role": "admin",
        "comment": "LGTM",
    }

    response = client.post("/api/v1/gitops/prs/1/review", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "MERGED"
    assert data["reviewed_by"] == "admin_user"


def test_review_pr_permission_denied(client, mock_pr_service):
    mock_pr_service.review_pull_request.side_effect = GitOpsPermissionError("Role not allowed to approve")

    payload = {
        "action": "approve",
        "reviewer": "dev_user",
        "reviewer_role": "developer",
    }

    response = client.post("/api/v1/gitops/prs/1/review", json=payload)
    assert response.status_code == 403


def test_commit_files(client, mock_commit_service):
    mock_commit_service.save_and_commit.return_value = "commit_sha_999"

    payload = {
        "branch_name": "feature/direct_fix",
        "commit_message": "Direct commit test",
        "author_name": "Dev Tester",
        "files": [
            {
                "path": "steps/click.json",
                "content": '{"type": "click", "selector": "#btn"}',
                "change_type": "add",
            }
        ],
    }

    response = client.post("/api/v1/gitops/commits", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["commit_sha"] == "commit_sha_999"
    assert data["branch_name"] == "feature/direct_fix"
