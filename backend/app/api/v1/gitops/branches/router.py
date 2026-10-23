from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status

from backend.app.api.dependencies.gitops import get_branch_service
from backend.app.api.v1.gitops.branches.requests import CreateBranchRequest
from backend.app.api.v1.gitops.branches.responses import (
    BranchInfoResponse,
    FileContentResponse,
    FileTreeItemResponse,
    GitCommitInfoResponse,
)
from backend.app.domains.gitops.application.branch_service import BranchService
from backend.app.domains.gitops.domain.exceptions import (
    GitOpsError,
    InvalidBranchNameError,
    ProtectedBranchError,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/branches", tags=["GitOps Branches"])


@router.get(
    "",
    response_model=list[BranchInfoResponse],
    summary="Liệt kê toàn bộ nhánh Git",
)
def list_branches(
    branch_service: BranchService = Depends(get_branch_service),
) -> list[BranchInfoResponse]:
    return branch_service.list_branches()


@router.post(
    "",
    response_model=BranchInfoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Tạo nhánh feature mới từ main",
)
def create_branch(
    payload: CreateBranchRequest,
    branch_service: BranchService = Depends(get_branch_service),
) -> BranchInfoResponse:
    try:
        return branch_service.create_feature_branch(
            branch_name=payload.branch_name,
            base_branch=payload.base_branch,
        )
    except (InvalidBranchNameError, ProtectedBranchError) as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err
    except Exception as err:
        logger.exception(f"🔥 Lỗi tạo nhánh '{payload.branch_name}': {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi tạo nhánh: {err}",
        ) from err


@router.delete(
    "/{branch_name:path}",
    status_code=status.HTTP_200_OK,
    summary="Xóa feature branch (chặn xóa main/master)",
)
def delete_branch(
    branch_name: str,
    force: bool = Query(False, description="Xóa cưỡng bức"),
    branch_service: BranchService = Depends(get_branch_service),
) -> dict:
    try:
        branch_service.delete_branch(branch_name=branch_name, force=force)
        return {"success": True, "message": f"Đã xóa nhánh '{branch_name}'."}
    except ProtectedBranchError as err:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(err),
        ) from err
    except GitOpsError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        ) from err


@router.get(
    "/{branch_name:path}/tree",
    response_model=list[FileTreeItemResponse],
    summary="Lấy cây thư mục của nhánh không cần checkout",
)
def get_file_tree(
    branch_name: str,
    branch_service: BranchService = Depends(get_branch_service),
) -> list[FileTreeItemResponse]:
    try:
        return branch_service.get_file_tree(branch=branch_name)
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy cây file cho nhánh '{branch_name}': {err}",
        ) from err


@router.get(
    "/{branch_name:path}/file",
    response_model=FileContentResponse,
    summary="Đọc nội dung file từ Git Blob mà không cần checkout",
)
def get_file_content(
    branch_name: str,
    path: str = Query(..., description="Đường dẫn tương đối của file trong repo"),
    branch_service: BranchService = Depends(get_branch_service),
) -> FileContentResponse:
    try:
        content = branch_service.get_file_content(rel_path=path, branch=branch_name)
        return FileContentResponse(branch=branch_name, path=path, content=content)
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Không tìm thấy file '{path}' trên nhánh '{branch_name}': {err}",
        ) from err


@router.get(
    "/{branch_name:path}/commits",
    response_model=list[GitCommitInfoResponse],
    summary="Lấy lịch sử commit của nhánh",
)
def get_commit_history(
    branch_name: str,
    limit: int = Query(10, ge=1, le=100),
    branch_service: BranchService = Depends(get_branch_service),
) -> list[GitCommitInfoResponse]:
    return branch_service.get_history(branch=branch_name, limit=limit)
