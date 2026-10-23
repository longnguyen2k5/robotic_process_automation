from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from backend.app.api.dependencies.gitops import (
    get_git_client,
    get_gitops_repo_path,
    get_pr_service,
)
from backend.app.domains.gitops.application.pr_service import PullRequestService
from backend.app.domains.gitops.application.scenario_service import (
    DependencyConflictError,
    ScenarioService,
)
from backend.app.domains.gitops.infrastructure.git_client import GitClient
from backend.app.infrastructure.database.session import get_db
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/scenarios", tags=["GitOps Scenarios Management"])


class RevertScenarioPayload(BaseModel):
    path: str = Field(..., description="Đường dẫn file kịch bản cần revert")
    commit_sha: str = Field(..., description="Commit SHA muốn revert về")
    author: str = Field(default="Developer", description="Người yêu cầu revert")
    comment: str | None = Field(None, description="Lý do revert")


# =========================================================================
# 1. DANH SÁCH DOMAINS & 3 LOẠI KỊCH BẢN
# =========================================================================

@router.get("/domains", summary="Lấy danh sách các domain nghiệp vụ hiện có")
def get_domains(
    repo_path: Path = Depends(get_gitops_repo_path),
) -> list[str]:
    return ScenarioService.get_all_domains(repo_path)


@router.get("/blueprints", summary="Liệt kê danh sách Blueprints kèm tóm tắt actions và fallback")
def list_blueprints(
    domain: str | None = Query(None, description="Lọc theo domain (vd: 'pizza', 'pizza_order') hoặc 'ALL'"),
    repo_path: Path = Depends(get_gitops_repo_path),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return ScenarioService.list_blueprints(
        repo_path=repo_path, db=db, domain_filter=domain
    )


@router.get("/actions", summary="Liệt kê danh sách Actions kèm tóm tắt steps và Blueprints phụ thuộc")
def list_actions(
    domain: str | None = Query(None, description="Lọc theo domain hoặc 'ALL'"),
    repo_path: Path = Depends(get_gitops_repo_path),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return ScenarioService.list_actions(
        repo_path=repo_path, db=db, domain_filter=domain
    )


@router.get("/steps", summary="Liệt kê danh sách Steps kèm tóm tắt và Actions phụ thuộc")
def list_steps(
    domain: str | None = Query(None, description="Lọc theo domain hoặc 'ALL'"),
    repo_path: Path = Depends(get_gitops_repo_path),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return ScenarioService.list_steps(
        repo_path=repo_path, db=db, domain_filter=domain
    )


@router.get("/inventory", summary="Liệt kê danh sách Targets & Launch Configs trong Object Repository")
def list_inventory(
    domain: str | None = Query(None, description="Lọc theo domain hoặc 'ALL'"),
    type: str | None = Query(None, description="Lọc theo loại: 'TARGET_WEB', 'TARGET_APP', 'LAUNCH_CONFIG' hoặc 'ALL'"),
    repo_path: Path = Depends(get_gitops_repo_path),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return ScenarioService.list_inventory(
        repo_path=repo_path, db=db, domain_filter=domain, item_type=type
    )


# =========================================================================
# 2. ĐỌC NỘI DUNG, LỊCH SỬ & REVERT
# =========================================================================

@router.get("/content", summary="Lấy nội dung raw của kịch bản để load vào Monaco Editor")
def get_scenario_content(
    path: str = Query(..., description="Đường dẫn tương đối của file (vd: 'domains/pizza/actions/FILL_FORM.yaml')"),
    repo_path: Path = Depends(get_gitops_repo_path),
) -> dict[str, Any]:
    try:
        return ScenarioService.get_scenario_raw_content(repo_path=repo_path, rel_path=path)
    except FileNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err


@router.get("/history", summary="Lấy lịch sử commits của một file kịch bản")
def get_scenario_history(
    path: str = Query(..., description="Đường dẫn file"),
    limit: int = Query(20, ge=1, le=100),
    git_client: GitClient = Depends(get_git_client),
) -> list[dict[str, Any]]:
    return ScenarioService.get_scenario_history(
        git_client=git_client, rel_path=path, limit=limit
    )


@router.get("/version-content", summary="Lấy nội dung file tại một commit lịch sử")
def get_scenario_version_content(
    path: str = Query(...),
    commit_sha: str = Query(...),
    git_client: GitClient = Depends(get_git_client),
) -> dict[str, Any]:
    try:
        return ScenarioService.get_scenario_version_content(
            git_client=git_client, rel_path=path, commit_sha=commit_sha
        )
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Không thể đọc file tại commit {commit_sha}: {err}",
        ) from err


@router.post("/revert", summary="Revert file về commit cũ thông qua Pull Request an toàn")
def revert_scenario_via_pr(
    payload: RevertScenarioPayload,
    git_client: GitClient = Depends(get_git_client),
    pr_service: PullRequestService = Depends(get_pr_service),
) -> dict[str, Any]:
    try:
        return ScenarioService.revert_scenario_via_pr(
            git_client=git_client,
            pr_service=pr_service,
            rel_path=payload.path,
            commit_sha=payload.commit_sha,
            author=payload.author,
            comment=payload.comment,
        )
    except Exception as err:
        logger.exception(f"Lỗi khi revert file qua PR: {err}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Không thể tạo PR revert: {err}",
        ) from err


# =========================================================================
# 3. XÓA (DELETE) KÈM CHẶN PHỤ THUỘC 3 TẦNG
# =========================================================================


@router.delete("", summary="Xóa kịch bản (Chặn xóa phụ thuộc Fail-Fast 3 tầng: Step, Action, Blueprint Fallback)")
def delete_scenario(
    path: str = Query(..., description="Đường dẫn file kịch bản cần xóa"),
    repo_path: Path = Depends(get_gitops_repo_path),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return ScenarioService.delete_scenario_file(
            repo_path=repo_path, rel_path=path, db=db
        )
    except FileNotFoundError as err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(err)) from err
    except DependencyConflictError as err:
        # 409 Conflict: trả về rõ ràng danh sách callers đang phụ thuộc
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": err.message,
                "callers": err.callers,
            },
        ) from err
    except Exception as err:
        logger.exception(f"Lỗi khi xóa kịch bản: {err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Lỗi xóa kịch bản: {err}",
        ) from err
