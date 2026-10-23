from __future__ import annotations

from pydantic import BaseModel, Field
from backend.app.domains.gitops.domain.models import FileChangeItem


class CommitFilesRequest(BaseModel):
    branch_name: str = Field(..., description="Nhánh cần commit (cấm nhánh main/master)")
    files: list[FileChangeItem] = Field(..., min_length=1, description="Danh sách file thay đổi")
    commit_message: str = Field(..., description="Nội dung commit message")
    author_name: str = Field("Developer", description="Tên tác giả commit")
    author_email: str = Field("dev@rpa.local", description="Email tác giả commit")
