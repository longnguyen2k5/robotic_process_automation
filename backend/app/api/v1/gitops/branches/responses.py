from __future__ import annotations

import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class BranchInfoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    commit_sha: str
    is_protected: bool = False
    commit_message: str = ""
    commit_date: datetime.datetime | None = None


class FileTreeItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    path: str
    type: Literal["file", "dir"]
    size: int | None = None


class GitCommitInfoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sha: str
    message: str
    author: str
    date: datetime.datetime


class FileContentResponse(BaseModel):
    branch: str
    path: str
    content: str
