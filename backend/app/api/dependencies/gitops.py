from __future__ import annotations

from pathlib import Path
from backend.app.core import config
from backend.app.domains.gitops.application.branch_service import BranchService
from backend.app.domains.gitops.application.commit_service import CommitService
from backend.app.domains.gitops.application.pr_service import PullRequestService
from backend.app.domains.gitops.infrastructure.git_client import GitClient


def get_gitops_repo_path() -> Path:
    """Trả về đường dẫn tới GitOps repository."""
    return config.GITOPS_DIR


def get_git_client() -> GitClient:
    """Dependency cung cấp GitClient wrapper."""
    return GitClient(repo_path=config.GITOPS_DIR)


def get_branch_service() -> BranchService:
    """Dependency cung cấp BranchService."""
    client = get_git_client()
    return BranchService(git_client=client)


def get_commit_service() -> CommitService:
    """Dependency cung cấp CommitService."""
    client = get_git_client()
    return CommitService(git_client=client)


def get_pr_service() -> PullRequestService:
    """Dependency cung cấp PullRequestService."""
    client = get_git_client()
    branch_service = BranchService(git_client=client)
    commit_service = CommitService(git_client=client)
    return PullRequestService(
        repo_path=config.GITOPS_DIR,
        git_client=client,
        branch_service=branch_service,
        commit_service=commit_service,
    )


__all__ = [
    "get_gitops_repo_path",
    "get_git_client",
    "get_branch_service",
    "get_commit_service",
    "get_pr_service",
]
