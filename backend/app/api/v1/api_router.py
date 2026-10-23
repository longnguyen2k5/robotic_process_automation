from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.v1.changes.router import router as changes_router
from backend.app.api.v1.compiler.router import router as compiler_router
from backend.app.api.v1.executions.router import router as executions_router
from backend.app.api.v1.gitops.router import router as gitops_router
from backend.app.api.v1.media.router import router as media_router
from backend.app.api.v1.plans.router import router as plans_router
from backend.app.api.v1.schedules.router import router as schedules_router

api_v1_router = APIRouter(prefix="/api/v1")

# Đăng ký các router thành phần của API v1 theo từng domain
api_v1_router.include_router(plans_router)
api_v1_router.include_router(changes_router)
api_v1_router.include_router(schedules_router)
api_v1_router.include_router(executions_router)
api_v1_router.include_router(gitops_router)
api_v1_router.include_router(compiler_router)
api_v1_router.include_router(media_router)

__all__ = ["api_v1_router"]

