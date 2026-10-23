import logging
import time

from backend.app.domains.gitops.domain.exceptions import (
    GitExecutionError,
    GitSyncError,
)
from backend.app.domains.gitops.domain.models import GitSyncResult
from backend.app.domains.gitops.infrastructure.git_client import GitClient

logger = logging.getLogger("gitops.sync_service")


class GitSyncService:
    """
    Application Service quản lý việc đồng bộ (pull / fetch / reset) mã nguồn GitOps
    từ Remote Git Server về máy chủ cục bộ (Worker).
    """

    def __init__(
        self,
        git_client: GitClient,
        remote_name: str = "origin",
        branch: str = "main",
    ):
        self.git_client = git_client
        self.remote_name = remote_name
        self.branch = branch

    def sync_from_remote(self) -> GitSyncResult:
        """
        Kéo và đồng bộ bản mới nhất từ remote Git Server:
        1. Kiểm tra remote 'origin' tồn tại không. Nếu không -> Chế độ Local-only.
        2. Nếu có remote -> Thực hiện fetch và hard reset về origin/main.
        3. Nếu lỗi mạng -> Fallback dùng commit local hiện có và ghi nhận log cảnh báo.
        """
        start_time = time.time()

        # 1. Kiểm tra nếu không có remote (Môi trường Local / Dev)
        if not self.git_client.has_remote(self.remote_name):
            logger.info(
                f"ℹ️ Repository không cấu hình remote '{self.remote_name}'. "
                f"Chạy ở chế độ Local-only (sử dụng mã nguồn local hiện tại)."
            )
            local_sha = ""
            try:
                info = self.git_client.get_branch_info(self.branch)
                local_sha = info.commit_sha
            except Exception:
                pass

            duration_ms = (time.time() - start_time) * 1000
            return GitSyncResult(
                synced=True,
                branch=self.branch,
                commit_sha=local_sha,
                duration_ms=duration_ms,
                message="Local-only mode: No remote configured",
            )

        # 2. Có Remote -> Tiến hành Fetch & Hard Reset
        try:
            logger.info(f"🔄 Đang kéo mã nguồn mới nhất từ '{self.remote_name}/{self.branch}'...")
            latest_sha = self.git_client.sync_hard_reset_main(
                remote_name=self.remote_name,
                branch=self.branch,
            )
            duration_ms = (time.time() - start_time) * 1000
            logger.info(f"✅ Kéo mã nguồn thành công! Commit SHA: {latest_sha} ({duration_ms:.0f}ms)")
            return GitSyncResult(
                synced=True,
                branch=self.branch,
                commit_sha=latest_sha,
                duration_ms=duration_ms,
                message=f"Synced successfully from {self.remote_name}/{self.branch}",
            )

        except GitExecutionError as ge:
            duration_ms = (time.time() - start_time) * 1000
            logger.warning(
                f"⚠️ Lỗi kết nối Remote Git Server: {ge}. "
                f"Hệ thống sẽ fallback sử dụng mã nguồn local hiện có."
            )
            try:
                local_info = self.git_client.get_branch_info(self.branch)
                return GitSyncResult(
                    synced=False,
                    branch=self.branch,
                    commit_sha=local_info.commit_sha,
                    duration_ms=duration_ms,
                    message=f"Remote sync failed, fallback to local commit: {str(ge)}",
                )
            except Exception as e:
                raise GitSyncError(f"Không thể đồng bộ từ remote và không tìm thấy bản local: {str(e)}") from ge
