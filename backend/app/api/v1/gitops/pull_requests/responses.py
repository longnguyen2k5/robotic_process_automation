from __future__ import annotations

import datetime
from pydantic import BaseModel, ConfigDict, Field
from backend.app.domains.gitops.domain.models import PRStatus, PullRequest


class PullRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str = ""
    source_branch: str
    target_branch: str = "main"
    author: str
    role: str = "developer"
    status: PRStatus = PRStatus.OPEN
    created_at: datetime.datetime
    updated_at: datetime.datetime
    reviewed_by: str | None = None
    reviewed_at: datetime.datetime | None = None
    review_comment: str | None = None
    merge_commit_sha: str | None = None
    files_changed: list[str] = Field(default_factory=list)


from typing import Literal


class FileDiffDetail(BaseModel):
    file_path: str
    change_type: Literal["added", "modified", "deleted"] = "modified"
    old_content: str = ""
    new_content: str = ""
    diff_patch: str = ""


class PRDiffResponse(BaseModel):
    pull_request: PullRequestResponse
    raw_diff: str
    changed_files: list[str]
    file_diffs: list[FileDiffDetail] = Field(default_factory=list)

