import tempfile
from pathlib import Path
import pytest

from backend.app.domains.gitops.domain.exceptions import (
    BranchNotFoundError,
    GitFileNotFoundError,
    PRMergeConflictError,
    ProtectedBranchError,
)
from backend.app.domains.gitops.domain.models import FileChangeItem, FileChangeType
from backend.app.domains.gitops.infrastructure.git_client import GitClient


@pytest.fixture
def temp_git_repo():
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir) / "test_repo"
        client = GitClient(repo_path)
        yield client


def test_git_client_init(temp_git_repo):
    client = temp_git_repo
    assert client.get_current_branch() == "main"
    assert client.branch_exists("main") is True
    assert "main" in client.list_branches()


def test_show_file_and_list_tree_without_checkout(temp_git_repo):
    client = temp_git_repo
    
    # Read initial README.md
    content = client.show_file("main", "README.md")
    assert "# RPA GitOps Repository" in content
    
    # List tree
    tree = client.list_tree("main")
    paths = [item.path for item in tree]
    assert "README.md" in paths


def test_commit_files_with_isolated_worktree(temp_git_repo):
    client = temp_git_repo
    
    # Commit a new blueprint and action to a feature branch
    files = [
        FileChangeItem(
            path="blueprints/login.yaml",
            content={"id": "login_bp", "name": "Login Blueprint"},
            change_type=FileChangeType.ADD,
        ),
        FileChangeItem(
            path="steps/input_user.json",
            content={"type": "input", "selector": "#username"},
            change_type=FileChangeType.ADD,
        ),
    ]
    
    commit_sha = client.commit_files_with_worktree(
        branch="feature/login-feature",
        files=files,
        message="feat: add login blueprint and step",
    )
    
    assert commit_sha != ""
    assert client.branch_exists("feature/login-feature") is True
    
    # Working tree of root repo is STILL on main!
    assert client.get_current_branch() == "main"
    
    # Main does NOT have the files yet (via show_file)
    with pytest.raises(GitFileNotFoundError):
        client.show_file("main", "blueprints/login.yaml")
        
    # Feature branch DOES have the files (via show_file)
    bp_content = client.show_file("feature/login-feature", "blueprints/login.yaml")
    assert "login_bp" in bp_content
    
    step_content = client.show_file("feature/login-feature", "steps/input_user.json")
    assert "#username" in step_content


def test_protect_main_from_direct_commit(temp_git_repo):
    client = temp_git_repo
    
    files = [
        FileChangeItem(
            path="danger.txt",
            content="hacked",
            change_type=FileChangeType.ADD,
        )
    ]
    with pytest.raises(ProtectedBranchError):
        client.commit_files_with_worktree(
            branch="main",
            files=files,
            message="dangerous commit",
        )


def test_merge_branch_to_main(temp_git_repo):
    client = temp_git_repo
    
    files = [
        FileChangeItem(
            path="blueprints/checkout.yaml",
            content={"id": "checkout_bp"},
            change_type=FileChangeType.ADD,
        )
    ]
    
    client.commit_files_with_worktree(
        branch="feature/checkout",
        files=files,
        message="feat: checkout blueprint",
    )
    
    # Merge into main
    merge_sha = client.merge_branch_to_main("feature/checkout", reviewer_name="Alice")
    assert merge_sha != ""
    
    # Now main HAS the file!
    content = client.show_file("main", "blueprints/checkout.yaml")
    assert "checkout_bp" in content
