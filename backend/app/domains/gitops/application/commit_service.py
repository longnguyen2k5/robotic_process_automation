import json
import logging
from typing import Any

import yaml

from backend.app.domains.gitops.domain.exceptions import (
    ProtectedBranchError,
    SchemaValidationError,
)
from backend.app.domains.gitops.domain.models import FileChangeItem, FileChangeType
from backend.app.domains.gitops.infrastructure.git_client import GitClient

logger = logging.getLogger("gitops.commit_service")


class CommitService:
    """
    Application Service quản lý việc validate nội dung file và tạo commit cô lập.
    Đảm bảo tương thích với cấu trúc mà Compiler (GitOpsLoader) có thể đọc được.
    """

    def __init__(self, git_client: GitClient):
        self.git_client = git_client

    def validate_file_content(self, file_item: FileChangeItem) -> None:
        """Kiểm tra tính hợp lệ về cú pháp YAML / JSON của file trước khi ghi."""
        if file_item.change_type == FileChangeType.DELETE:
            return

        path = file_item.path.lower()
        raw_content = file_item.content

        if raw_content is None:
            raise SchemaValidationError(f"Nội dung file '{file_item.path}' không được để trống.")

        # Nếu là string, thử parse cú pháp
        if isinstance(raw_content, str):
            if path.endswith((".yaml", ".yml")):
                try:
                    yaml.safe_load(raw_content)
                except Exception as e:
                    raise SchemaValidationError(f"Lỗi cú pháp YAML trong file '{file_item.path}': {str(e)}")
            elif path.endswith(".json"):
                try:
                    json.loads(raw_content)
                except Exception as e:
                    raise SchemaValidationError(f"Lỗi cú pháp JSON trong file '{file_item.path}': {str(e)}")

    def save_and_commit(
        self,
        branch_name: str,
        files: list[FileChangeItem],
        commit_message: str,
        author_name: str = "Developer",
        author_email: str = "dev@rpa.local",
    ) -> str:
        """
        Xác thực và ghi file vào branch cô lập qua Git Worktree.
        Chặn tuyệt đối nếu branch_name là 'main' hoặc 'master'.
        """
        clean_branch = branch_name.strip()
        if clean_branch in self.git_client.PROTECTED_BRANCHES:
            raise ProtectedBranchError(
                f"Cấm ghi trực tiếp vào nhánh được bảo vệ: '{clean_branch}'. Hãy tạo Pull Request từ feature branch."
            )

        if not files:
            raise ValueError("Danh sách file commit không được rỗng.")

        # Validate tất cả các file trước khi commit
        for f in files:
            self.validate_file_content(f)

        # Thực hiện commit cô lập qua worktree
        commit_sha = self.git_client.commit_files_with_worktree(
            branch=clean_branch,
            files=files,
            message=commit_message,
            author_name=author_name,
            author_email=author_email,
        )

        return commit_sha
