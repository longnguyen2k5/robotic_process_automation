import tempfile
from pathlib import Path
import pytest

from backend.app.domains.gitops.application.commit_service import CommitService
from backend.app.domains.gitops.domain.exceptions import (
    ProtectedBranchError,
    SchemaValidationError,
)
from backend.app.domains.gitops.domain.models import FileChangeItem, FileChangeType
from backend.app.domains.gitops.infrastructure.git_client import GitClient


@pytest.fixture
def commit_service():
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir) / "test_repo"
        client = GitClient(repo_path)
        service = CommitService(client)
        yield service, client


def test_commit_service_block_main(commit_service):
    service, _ = commit_service
    files = [FileChangeItem(path="actions/act.yaml", content="id: 1")]
    
    with pytest.raises(ProtectedBranchError):
        service.save_and_commit("main", files, "commit to main")


def test_commit_service_syntax_validation(commit_service):
    service, _ = commit_service
    
    # Invalid YAML
    invalid_yaml = [FileChangeItem(path="blueprints/bad.yaml", content="key: : [unbalanced")]
    with pytest.raises(SchemaValidationError):
        service.save_and_commit("feature/test", invalid_yaml, "invalid yaml")
        
    # Invalid JSON
    invalid_json = [FileChangeItem(path="steps/bad.json", content="{key: incomplete")]
    with pytest.raises(SchemaValidationError):
        service.save_and_commit("feature/test", invalid_json, "invalid json")


def test_commit_service_valid_commit(commit_service):
    service, client = commit_service
    
    files = [
        FileChangeItem(
            path="blueprints/auth.yaml",
            content="name: auth_flow\nversion: 1.0",
        ),
        FileChangeItem(
            path="steps/click.json",
            content='{"type": "click", "selector": "#btn-login"}',
        ),
    ]
    
    sha = service.save_and_commit(
        branch_name="feature/auth",
        files=files,
        commit_message="Add auth blueprint",
    )
    
    assert sha != ""
    assert client.show_file("feature/auth", "blueprints/auth.yaml").strip() == "name: auth_flow\nversion: 1.0"
