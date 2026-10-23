from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

from backend.app.api.v1.api_router import api_v1_router
from backend.app.core import config
from backend.app.domains.dispatcher.domain.exceptions import (
    InvalidPlanInputError,
    WorkflowDispatchError,
)
from backend.app.domains.gitops.domain.exceptions import (
    GitOpsError,
    GitOpsPermissionError,
    InvalidBranchNameError,
    PRAlreadyReviewedError,
    PRNotFoundError,
    ProtectedBranchError,
    SchemaValidationError,
)
from backend.app.infrastructure.database.session import (
    check_db_connection,
    init_db,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("rpa_server")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Quản lý vòng đời ứng dụng FastAPI: Khởi tạo kết nối khi startup và giải phóng tài nguyên khi shutdown.
    """
    logger.info("🚀 Đang khởi động RPA Backend Server...")

    # 1. Đảm bảo thư mục Audit Artifacts (Screenshots, Traces) tồn tại
    config.AUDIT_MEDIAS_DIR.mkdir(parents=True, exist_ok=True)

    # 2. Kiểm tra kết nối Database và khởi tạo bảng
    db_ok = check_db_connection()
    if db_ok:
        logger.info("✅ Kết nối Database PostgreSQL thành công.")
        try:
            init_db()
        except Exception as e:
            logger.error(f"❌ Lỗi tự động tạo bảng Database: {e}")
    else:
        logger.warning(
            "⚠️ Không thể kết nối Database PostgreSQL. Một số tính năng lưu vết có thể bị gián đoạn."
        )

    yield

    logger.info("🛑 RPA Backend Server đang tắt...")


def create_app() -> FastAPI:
    """
    Factory khởi tạo và cấu hình ứng dụng FastAPI.
    """
    app = FastAPI(
        title="RPA Automation & Orchestration Platform API",
        description="Hệ thống điều phối thực thi RPA Blueprint qua Temporal, GitOps versioning, Compiler và Quản lý Lịch sử thực thi.",
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # =========================================================================
    # CORS MIDDLEWARE
    # =========================================================================
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # =========================================================================
    # GLOBAL EXCEPTION HANDLERS
    # =========================================================================
    @app.exception_handler(PRNotFoundError)
    async def pr_not_found_handler(request: Request, exc: PRNotFoundError):
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"error": "PR_NOT_FOUND", "message": str(exc)},
        )

    @app.exception_handler(PRAlreadyReviewedError)
    async def pr_already_reviewed_handler(request: Request, exc: PRAlreadyReviewedError):
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"error": "PR_ALREADY_REVIEWED", "message": str(exc)},
        )

    @app.exception_handler(ProtectedBranchError)
    async def protected_branch_handler(request: Request, exc: ProtectedBranchError):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"error": "PROTECTED_BRANCH_VIOLATION", "message": str(exc)},
        )

    @app.exception_handler(GitOpsPermissionError)
    async def gitops_permission_handler(request: Request, exc: GitOpsPermissionError):
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"error": "PERMISSION_DENIED", "message": str(exc)},
        )

    @app.exception_handler(InvalidBranchNameError)
    async def invalid_branch_handler(request: Request, exc: InvalidBranchNameError):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "INVALID_BRANCH_NAME", "message": str(exc)},
        )

    @app.exception_handler(SchemaValidationError)
    async def schema_validation_handler(request: Request, exc: SchemaValidationError):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "SCHEMA_VALIDATION_ERROR", "message": str(exc)},
        )

    @app.exception_handler(InvalidPlanInputError)
    async def invalid_plan_input_handler(request: Request, exc: InvalidPlanInputError):
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"error": "INVALID_PLAN_INPUT", "message": str(exc)},
        )

    @app.exception_handler(WorkflowDispatchError)
    async def workflow_dispatch_handler(request: Request, exc: WorkflowDispatchError):
        return JSONResponse(
            status_code=status.HTTP_502_BAD_GATEWAY,
            content={"error": "WORKFLOW_DISPATCH_ERROR", "message": str(exc)},
        )

    # =========================================================================
    # STATIC FILES MOUNT (Audit Artifacts: Screenshots, Traces)
    # =========================================================================
    if config.AUDIT_MEDIAS_DIR.exists():
        app.mount(
            "/static/audit",
            StaticFiles(directory=str(config.AUDIT_MEDIAS_DIR)),
            name="audit_media",
        )

    # =========================================================================
    # HEALTH CHECK & SYSTEM ENDPOINTS
    # =========================================================================
    @app.get("/health", tags=["System Health"])
    def health_check():
        return {"status": "ok", "service": "rpa-backend", "version": "1.0.0"}

    @app.get("/ready", tags=["System Health"])
    def readiness_check():
        db_connected = check_db_connection()
        return {
            "status": "ready" if db_connected else "degraded",
            "database_connected": db_connected,
        }

    # =========================================================================
    # REGISTER API V1 ROUTER
    # =========================================================================
    app.include_router(api_v1_router)

    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run(
        "backend.app.server:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
