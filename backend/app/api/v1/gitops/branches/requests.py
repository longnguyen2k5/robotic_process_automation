from __future__ import annotations

from pydantic import BaseModel, Field


class CreateBranchRequest(BaseModel):
    branch_name: str = Field(..., description="Tên feature branch cần tạo")
    base_branch: str = Field("main", description="Nhánh gốc để rẽ nhánh")
