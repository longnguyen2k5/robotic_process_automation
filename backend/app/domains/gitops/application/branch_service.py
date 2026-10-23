import re
from typing import Any

from backend.app.domains.gitops.domain.exceptions import (
    InvalidBranchNameError,
    ProtectedBranchError,
)
from backend.app.domains.gitops.domain.models import (
    BranchInfo,
    FileTreeItem,
    GitCommitInfo,
)
from backend.app.domains.gitops.infrastructure.git_client import GitClient


class BranchService:
    """Application Service quản lý các thao tác liên quan đến nhánh Git và đọc cây file."""

    BRANCH_NAME_PATTERN = re.compile(r"^[a-zA-Z0-9_\-\.\/]+$")

    def __init__(self, git_client: GitClient):
        self.git_client = git_client

    def validate_branch_name(self, branch_name: str) -> str:
        """Kiểm tra và chuẩn hóa tên nhánh."""
        clean_name = branch_name.strip()
        if not clean_name:
            raise InvalidBranchNameError("Tên nhánh không được để trống.")

        if not self.BRANCH_NAME_PATTERN.match(clean_name):
            raise InvalidBranchNameError(
                f"Tên nhánh '{clean_name}' chứa ký tự không hợp lệ. Chỉ chấp nhận chữ cái, số, _, -, ., /"
            )

        if clean_name.startswith("/") or clean_name.endswith("/") or ".." in clean_name:
            raise InvalidBranchNameError(f"Tên nhánh '{clean_name}' không hợp lệ.")

        return clean_name

    def get_current_branch(self) -> str:
        """Lấy tên nhánh hiện tại của working tree."""
        return self.git_client.get_current_branch()

    def list_branches(self) -> list[BranchInfo]:
        """Liệt kê toàn bộ nhánh kèm thông tin commit mới nhất."""
        branch_names = self.git_client.list_branches()
        results: list[BranchInfo] = []
        for name in branch_names:
            try:
                info = self.git_client.get_branch_info(name)
                results.append(info)
            except Exception:
                results.append(
                    BranchInfo(
                        name=name,
                        commit_sha="",
                        is_protected=name in self.git_client.PROTECTED_BRANCHES,
                    )
                )
        return results

    def create_feature_branch(
        self, branch_name: str, base_branch: str = "main"
    ) -> BranchInfo:
        """Tạo nhánh mới từ base_branch."""
        clean_name = self.validate_branch_name(branch_name)
        if clean_name in self.git_client.PROTECTED_BRANCHES:
            raise ProtectedBranchError(
                f"Không được phép tạo đè nhánh được bảo vệ: '{clean_name}'."
            )

        self.git_client.create_branch(clean_name, base_branch=base_branch)
        return self.git_client.get_branch_info(clean_name)

    def delete_branch(self, branch_name: str, force: bool = False) -> bool:
        """Xóa nhánh (chặn xóa main)."""
        clean_name = self.validate_branch_name(branch_name)
        self.git_client.delete_branch(clean_name, force=force)
        return True

    def get_file_tree(self, branch: str = "main") -> list[FileTreeItem]:
        """Lấy danh sách file của nhánh mà không checkout."""
        return self.git_client.list_tree(branch=branch)

    def get_file_content(self, rel_path: str, branch: str = "main") -> str:
        """Đọc nội dung file từ Git Blob mà không checkout."""
        return self.git_client.show_file(branch=branch, rel_path=rel_path)

    def get_history(self, branch: str = "main", limit: int = 10) -> list[GitCommitInfo]:
        """Lấy lịch sử commit."""
        return self.git_client.get_log(branch=branch, limit=limit)
