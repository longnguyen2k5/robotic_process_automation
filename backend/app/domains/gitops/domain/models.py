from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class PRStatus(str, Enum):
    OPEN = "OPEN"
    APPROVED = "APPROVED"
    MERGED = "MERGED"
    REJECTED = "REJECTED"
    CLOSED = "CLOSED"


class FileChangeType(str, Enum):
    ADD = "add"
    MODIFY = "modify"
    DELETE = "delete"


class FileChangeItem(BaseModel):
    """Mô tả một file cần thêm, sửa hoặc xóa trong commit (sử dụng trong GitClient)."""
    path: str = Field(..., description="Đường dẫn tương đối của file trong repository (ví dụ: blueprints/my_bp.yaml)")
    content: str | dict[str, Any] | None = Field(default=None, description="Nội dung chuỗi hoặc dict (nếu là YAML/JSON)")
    change_type: FileChangeType = Field(default=FileChangeType.ADD, description="Loại thay đổi: add, modify, delete")


class StudioFileChangeItem(BaseModel):
    """Mô tả request file từ frontend (không bao gồm path)."""
    extension: Literal[".yaml", ".yml", ".json"] = Field(..., description="Định dạng file (.yaml, .json)")
    content: str | dict[str, Any] = Field(..., description="Nội dung chuỗi hoặc dict YAML/JSON")
    change_type: FileChangeType = Field(default=FileChangeType.ADD, description="Loại thay đổi: add, modify, delete")


class CreatePRRequest(BaseModel):
    """Yêu cầu tạo Pull Request mới kèm commit các file thay đổi."""
    title: str = Field(..., description="Tiêu đề Pull Request")
    description: str = Field(default="", description="Mô tả chi tiết các thay đổi")
    author: str = Field(..., description="Tên người tạo PR")
    role: str = Field(default="developer", description="Vai trò của người tạo (developer, operator, etc.)")
    branch_name: str | None = Field(default=None, description="Tên nhánh riêng biệt (nếu không truyền sẽ tự sinh feature/{author}_{uuid})")
    files: list[StudioFileChangeItem] = Field(..., min_length=1, description="Danh sách các file thay đổi (không kèm path)")


class ReviewPRRequest(BaseModel):
    """Yêu cầu duyệt hoặc từ chối Pull Request."""
    action: Literal["approve", "reject"] = Field(..., description="Hành động duyệt: approve hoặc reject")
    reviewer: str = Field(..., description="Tên người duyệt")
    reviewer_role: str = Field(default="lead_reviewer", description="Vai trò người duyệt (chỉ lead_reviewer hoặc admin mới được merge)")
    comment: str | None = Field(default=None, description="Nhận xét / lý do từ chối")


class PullRequest(BaseModel):
    """Thông tin chi tiết một Pull Request."""
    id: int
    title: str
    description: str = ""
    source_branch: str
    target_branch: str = "main"
    author: str
    role: str = "developer"
    status: PRStatus = PRStatus.OPEN
    created_at: datetime
    updated_at: datetime
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None
    review_comment: str | None = None
    merge_commit_sha: str | None = None
    files_changed: list[str] = Field(default_factory=list)


class BranchInfo(BaseModel):
    """Thông tin của một nhánh Git."""
    name: str
    commit_sha: str
    is_protected: bool = False
    commit_message: str = ""
    commit_date: datetime | None = None


class FileTreeItem(BaseModel):
    """Mô tả một node file/folder trong cây thư mục của nhánh."""
    path: str
    type: Literal["file", "dir"]
    size: int | None = None


class GitCommitInfo(BaseModel):
    """Thông tin tóm tắt một Git commit."""
    sha: str
    message: str
    author: str
    date: datetime


class GitSyncResult(BaseModel):
    """Kết quả đồng bộ GitOps repository từ Remote."""
    synced: bool
    branch: str = "main"
    commit_sha: str = ""
    duration_ms: float = 0.0
    message: str = ""
