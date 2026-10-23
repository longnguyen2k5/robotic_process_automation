from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.api.dependencies.gitops import get_pr_service
from backend.app.api.v1.gitops.pull_requests.requests import (
    CreatePRRequest,
    ReviewPRRequest,
)
from backend.app.api.v1.gitops.pull_requests.responses import (
    PRDiffResponse,
    PullRequestResponse,
)
from backend.app.domains.gitops.application.pr_service import PullRequestService
from backend.app.domains.gitops.domain.exceptions import (
    GitOpsPermissionError,
    PRAlreadyReviewedError,
    PRMergeConflictError,
    PRNotFoundError,
    ProtectedBranchError,
    SchemaValidationError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/prs", tags=["GitOps Pull Requests"])


@router.get(
    "",
    response_model=list[PullRequestResponse],
    summary="Danh sách Pull Requests",
)
def list_pull_requests(
    status_filter: str | None = Query(None, alias="status", description="Lọc theo OPEN, MERGED, REJECTED"),
    pr_service: PullRequestService = Depends(get_pr_service),
) -> list[PullRequestResponse]:
    return pr_service.list_prs(status=status_filter)


@router.post(
    "",
    response_model=PullRequestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo Pull Request mới",
    description="Tự động tạo feature branch từ main, ghi nhận các file thay đổi qua commit cô lập và tạo PR.",
)
def create_pull_request(
    payload: CreatePRRequest,
    pr_service: PullRequestService = Depends(get_pr_service),
) -> PullRequestResponse:
    try:
        return pr_service.create_pull_request(payload)
    except SchemaValidationError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Lỗi xác thực file trong PR: {err}",
        ) from err
    except ProtectedBranchError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"🔥 Lỗi tạo Pull Request: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi tạo PR: {err}",
        ) from err


@router.get(
    "/{pr_id}",
    response_model=PullRequestResponse,
    summary="Lấy thông tin chi tiết một Pull Request",
)
def get_pull_request(
    pr_id: int,
    pr_service: PullRequestService = Depends(get_pr_service),
) -> PullRequestResponse:
    try:
        return pr_service.get_pr(pr_id)
    except PRNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err


@router.get(
    "/{pr_id}/diff",
    response_model=PRDiffResponse,
    summary="Lấy Git diff chi tiết giữa feature branch của PR và main",
)
def get_pull_request_diff(
    pr_id: int,
    pr_service: PullRequestService = Depends(get_pr_service),
) -> PRDiffResponse:
    try:
        data = pr_service.get_pr_diff(pr_id)
        return PRDiffResponse(
            pull_request=data["pull_request"],
            raw_diff=data["raw_diff"],
            changed_files=data["changed_files"],
            file_diffs=data.get("file_diffs", []),
        )
    except PRNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err


@router.post(
    "/{pr_id}/review",
    response_model=PullRequestResponse,
    summary="Duyệt (Approve & Merge) hoặc Từ chối (Reject) Pull Request",
    description="Kiểm tra RBAC (chỉ lead_reviewer / admin mới được approve và merge vào main).",
)
def review_pull_request(
    pr_id: int,
    payload: ReviewPRRequest,
    pr_service: PullRequestService = Depends(get_pr_service),
) -> PullRequestResponse:
    try:
        return pr_service.review_pull_request(pr_id=pr_id, request=payload)
    except PRNotFoundError as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(err),
        ) from err
    except PRAlreadyReviewedError as err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(err),
        ) from err
    except PRMergeConflictError as err:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(err),
        ) from err
    except GitOpsPermissionError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"🔥 Lỗi khi review PR #{pr_id}: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi review PR: {err}",
        ) from err
