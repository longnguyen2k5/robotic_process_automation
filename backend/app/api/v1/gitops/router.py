from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.v1.gitops.branches.router import router as branches_router
from backend.app.api.v1.gitops.commits.router import router as commits_router
from backend.app.api.v1.gitops.dependencies.router import router as dependencies_router
from backend.app.api.v1.gitops.pull_requests.router import router as prs_router
from backend.app.api.v1.gitops.scenarios.router import router as scenarios_router

router = APIRouter(prefix="/gitops")

router.include_router(branches_router)
router.include_router(prs_router)
router.include_router(commits_router)
router.include_router(dependencies_router)
router.include_router(scenarios_router)

__all__ = ["router"]


