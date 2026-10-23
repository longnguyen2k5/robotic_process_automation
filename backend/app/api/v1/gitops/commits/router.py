from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.api.dependencies.gitops import get_commit_service
from backend.app.api.v1.gitops.commits.requests import CommitFilesRequest
from backend.app.api.v1.gitops.commits.responses import CommitFilesResponse
from backend.app.domains.gitops.application.commit_service import CommitService
from backend.app.domains.gitops.domain.exceptions import (
    ProtectedBranchError,
    SchemaValidationError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/commits", tags=["GitOps Commits"])


@router.post(
    "",
    response_model=CommitFilesResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ghi và commit files vào branch cô lập",
    description="Validate cú pháp YAML/JSON và commit các file vào feature branch (chặn commit trực tiếp vào main/master).",
)
def commit_files(
    payload: CommitFilesRequest,
    commit_service: CommitService = Depends(get_commit_service),
) -> CommitFilesResponse:
    try:
        commit_sha = commit_service.save_and_commit(
            branch_name=payload.branch_name,
            files=payload.files,
            commit_message=payload.commit_message,
            author_name=payload.author_name,
            author_email=payload.author_email,
        )

        return CommitFilesResponse(
            commit_sha=commit_sha,
            branch_name=payload.branch_name,
            files_committed=[f.path for f in payload.files],
            message=f"Đã commit thành công {len(payload.files)} files vào branch '{payload.branch_name}'.",
        )
    except SchemaValidationError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Lỗi validate nội dung file: {err}",
        ) from err
    except ProtectedBranchError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except ValueError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"🔥 Lỗi khi commit files vào branch '{payload.branch_name}': {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi commit files: {err}",
        ) from err
