from __future__ import annotations

from pydantic import BaseModel, Field


class CommitFilesResponse(BaseModel):
    commit_sha: str = Field(..., description="Mã SHA của commit vừa tạo")
    branch_name: str = Field(..., description="Nhánh vừa commit")
    files_committed: list[str] = Field(default_factory=list, description="Danh sách đường dẫn các file đã commit")
    message: str = "Đã commit file thành công."
