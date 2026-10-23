from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from backend.app.api.dependencies.gitops import get_gitops_repo_path
from backend.app.core import config
from backend.app.domains.gitops.application.dependency_index_service import (
    DependencyIndexService,
)
from backend.app.infrastructure.database.session import get_db
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/dependencies", tags=["GitOps Dependency Graph"])


class DependencyItemResponse(BaseModel):
    caller_id: str
    callee_id: str
    caller_type: str
    callee_type: str


class DependencyListResponse(BaseModel):
    items: list[DependencyItemResponse]
    total: int
    limit: int
    offset: int


class DependencyGraphResponse(BaseModel):
    nodes: list[dict[str, str]]
    edges: list[dict[str, str]]
    total_nodes: int
    total_edges: int


class WebhookMergedPayload(BaseModel):
    ref: str | None = Field(None, description="Nhánh vừa merge (vd: 'refs/heads/main')")
    files_changed: list[str] = Field(
        default_factory=list,
        description="Danh sách đường dẫn các file đã thay đổi trong commit/merge",
    )


@router.get(
    "/callers",
    response_model=DependencyListResponse,
    summary="Tìm danh sách kịch bản gọi (Impact Analysis)",
    description=(
        "Truy vấn ngược: Ai đang gọi file/action này? "
        "Giúp phân tích tác động khi chuẩn bị sửa đổi một action hoặc step."
    ),
)
def get_callers(
    callee_id: str = Query(
        ...,
        description="ID của file được gọi (vd: 'actions/core/login' hoặc 'steps/click')",
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> DependencyListResponse:
    results, total = DependencyIndexService.get_callers(
        db=db, callee_id=callee_id, limit=limit, offset=offset
    )
    items = [
        DependencyItemResponse(
            caller_id=r.caller_id,
            callee_id=r.callee_id,
            caller_type=r.caller_type,
            callee_type=r.callee_type,
        )
        for r in results
    ]
    return DependencyListResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/callees",
    response_model=DependencyListResponse,
    summary="Tìm danh sách phụ thuộc của một kịch bản",
    description="Truy vấn xuôi: Kịch bản (Blueprint/Action) này đang phụ thuộc vào những Action/Step nào?",
)
def get_callees(
    caller_id: str = Query(
        ..., description="ID của file gọi (vd: 'blueprints/ecommerce/checkout')"
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
) -> DependencyListResponse:
    results, total = DependencyIndexService.get_callees(
        db=db, caller_id=caller_id, limit=limit, offset=offset
    )
    items = [
        DependencyItemResponse(
            caller_id=r.caller_id,
            callee_id=r.callee_id,
            caller_type=r.caller_type,
            callee_type=r.callee_type,
        )
        for r in results
    ]
    return DependencyListResponse(
        items=items, total=total, limit=limit, offset=offset
    )


@router.get(
    "/graph",
    response_model=DependencyGraphResponse,
    summary="Lấy dữ liệu đồ thị phụ thuộc (Nodes & Edges)",
    description="Phục vụ vẽ sơ đồ mạng lưới quan hệ giữa các Blueprint, Action, Step trên UI.",
)
def get_dependency_graph(
    root_id: str | None = Query(
        None, description="Lọc quanh một node trung tâm (tùy chọn)"
    ),
    db: Session = Depends(get_db),
) -> DependencyGraphResponse:
    data = DependencyIndexService.get_dependency_graph(db=db, root_id=root_id)
    return DependencyGraphResponse(**data)


@router.post(
    "/sync",
    summary="Đồng bộ toàn bộ Mục lục GitOps vào PostgreSQL",
    description="Quét toàn bộ repository GitOps và tái tạo lại toàn bộ bảng dependency_links.",
)
def sync_all_dependencies(
    db: Session = Depends(get_db),
    repo_path: Path = Depends(get_gitops_repo_path),
) -> dict[str, Any]:
    if not repo_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Đường dẫn GitOps repository không tồn tại: {repo_path}",
        )
    stats = DependencyIndexService.reindex_all_repository(db=db, repo_path=repo_path)
    return {
        "status": "success",
        "message": "Đã hoàn tất đồng bộ đồ thị phụ thuộc GitOps.",
        "stats": stats,
    }


@router.post(
    "/webhook/merged",
    summary="Webhook tiếp nhận thông báo Merge từ Git / CI-CD",
    description="Tự động đọc danh sách file vừa merge và thực hiện UPSERT vào bảng dependency_links.",
)
def handle_git_merged_webhook(
    payload: WebhookMergedPayload,
    db: Session = Depends(get_db),
    repo_path: Path = Depends(get_gitops_repo_path),
) -> dict[str, Any]:
    if not repo_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Đường dẫn GitOps repository không tồn tại: {repo_path}",
        )

    if payload.files_changed:
        stats = DependencyIndexService.reindex_pr_files(
            db=db, repo_path=repo_path, files_changed=payload.files_changed
        )
        return {
            "status": "success",
            "mode": "incremental",
            "stats": stats,
        }
    else:
        # Nếu không cung cấp danh sách file cụ thể, thực hiện full reindex
        stats = DependencyIndexService.reindex_all_repository(
            db=db, repo_path=repo_path
        )
        return {
            "status": "success",
            "mode": "full",
            "stats": stats,
        }
