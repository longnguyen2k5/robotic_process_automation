import subprocess
import tempfile
from pathlib import Path

import pytest

from backend.app.domains.gitops.application.sync_service import GitSyncService
from backend.app.domains.gitops.domain.models import FileChangeItem, FileChangeType
from backend.app.domains.gitops.infrastructure.git_client import GitClient


def run_cmd(cmd: list[str], cwd: Path):
    subprocess.run(
        cmd,
        cwd=str(cwd),
        check=True,
        capture_output=True,
        text=True,
    )


def test_sync_service_local_only():
    """Kiểm tra khi không có remote, GitSyncService hoạt động an toàn ở chế độ Local-only."""
    with tempfile.TemporaryDirectory() as tmp_dir:
        repo_path = Path(tmp_dir) / "local_repo"
        client = GitClient(repo_path)
        sync_service = GitSyncService(git_client=client)

        result = sync_service.sync_from_remote()
        assert result.synced is True
        assert result.branch == "main"
        assert "Local-only" in result.message


def test_sync_service_with_bare_remote():
    """
    Kiểm tra luồng phân tán thực tế:
    1. Tạo một bare remote repo (đóng vai trò GitHub / Central Git Server).
    2. Client A (FastAPI) push commit mới lên remote.
    3. Client B (Worker) gọi sync_from_remote() -> pull & hard reset chính xác commit mới nhất.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        base_path = Path(tmp_dir)
        remote_bare = base_path / "central_remote.git"
        node_a_path = base_path / "node_a_fastapi"
        node_b_path = base_path / "node_b_worker"

        # 1. Khởi tạo Bare Remote
        remote_bare.mkdir(parents=True, exist_ok=True)
        run_cmd(["git", "init", "--bare", "-b", "main"], cwd=remote_bare)

        # 2. Node A (FastAPI): clone / init và push commit đầu tiên
        client_a = GitClient(node_a_path)
        run_cmd(["git", "remote", "add", "origin", str(remote_bare)], cwd=node_a_path)
        client_a.push(remote_name="origin", branch="main", set_upstream=True)

        # 3. Node B (Worker): clone từ remote
        run_cmd(["git", "clone", str(remote_bare), str(node_b_path)], cwd=base_path)
        client_b = GitClient(node_b_path)
        sync_service_b = GitSyncService(git_client=client_b)

        # 4. Node A thêm file Blueprint mới vào feature branch, merge vào main và push lên remote
        files = [
            FileChangeItem(
                path="blueprints/distributed_bp.yaml",
                content="id: distributed_bp\nname: Distributed RPA Blueprint",
                change_type=FileChangeType.ADD,
            )
        ]
        client_a.commit_files_with_worktree(
            branch="feature/dist-test",
            files=files,
            message="feat: distributed bp",
        )
        client_a.merge_branch_to_main("feature/dist-test", reviewer_name="Admin")
        client_a.push(remote_name="origin", branch="main")

        # 5. Trước khi sync: Node B chưa có file distributed_bp.yaml trên ổ đĩa
        assert not (node_b_path / "blueprints" / "distributed_bp.yaml").exists()

        # 6. Node B (Worker) thực hiện sync_from_remote()
        sync_res = sync_service_b.sync_from_remote()
        assert sync_res.synced is True

        # 7. Sau khi sync: File đã xuất hiện trên ổ đĩa của Node B!
        target_file = node_b_path / "blueprints" / "distributed_bp.yaml"
        assert target_file.exists()
        assert "Distributed RPA Blueprint" in target_file.read_text(encoding="utf-8")
