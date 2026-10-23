import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent  # RPA_Project
WORKSPACE_ROOT = PROJECT_ROOT.parent  # Work

# TEMPORAL CONFIG
TEMPORAL_HOST = os.getenv("TEMPORAL_HOST", "localhost:7233")
TEMPORAL_NAMESPACE = os.getenv("TEMPORAL_NAMESPACE", "default")

# Cấu hình Task Queue mặc định
DEFAULT_TASK_QUEUE = os.getenv("TEMPORAL_TASK_QUEUE", "rpa-task-queue")

# Cấu hình Host định danh máy & Task Queue riêng của máy (Host Affinity)
import socket
_default_machine_id = socket.gethostname().lower().replace(" ", "_").replace(".", "_")
RPA_MACHINE_ID = os.getenv("RPA_MACHINE_ID", _default_machine_id)
HOST_TASK_QUEUE = os.getenv("TEMPORAL_HOST_TASK_QUEUE", f"rpa-host-{RPA_MACHINE_ID}")

# DATABASE CONFIG (PostgreSQL trên WSL/Docker)
POSTGRES_USER = os.getenv("POSTGRES_USER", os.getenv("DB_USER", "admin"))
POSTGRES_PASSWORD = os.getenv(
    "POSTGRES_PASSWORD", os.getenv("DB_PASSWORD", "secretpassword")
)
POSTGRES_HOST = os.getenv("POSTGRES_HOST", os.getenv("DB_HOST", "localhost"))
POSTGRES_PORT = int(os.getenv("POSTGRES_PORT", os.getenv("DB_PORT", "5433")))
POSTGRES_DB = os.getenv("POSTGRES_DB", os.getenv("DB_NAME", "rpa_gitops_db"))

# DATABASE URL (Sync & Async)
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}",
)
ASYNC_DATABASE_URL = os.getenv(
    "ASYNC_DATABASE_URL",
    f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}",
)

_gitops_env = os.getenv("GITOPS_DIR", "RPA_gitops")
if Path(_gitops_env).is_absolute():
    GITOPS_DIR = Path(_gitops_env).resolve()
elif (WORKSPACE_ROOT / _gitops_env).exists():
    GITOPS_DIR = (WORKSPACE_ROOT / _gitops_env).resolve()
elif (PROJECT_ROOT / _gitops_env).exists():
    GITOPS_DIR = (PROJECT_ROOT / _gitops_env).resolve()
else:
    GITOPS_DIR = (WORKSPACE_ROOT / "RPA_gitops").resolve()

IS_TESTING = os.getenv("TESTING", "False") == "True"

# Thư mục gốc quản lý toàn bộ Audit (Logs & Medias)
_audit_root_env = os.getenv("RPA_AUDIT_ROOT", "audit")
AUDIT_ROOT_DIR = (PROJECT_ROOT / _audit_root_env).resolve()

# 1. Thư mục chuyên trách cho Text Logs (System logs, runner logs, debug traces...)
AUDIT_LOGS_DIR = (AUDIT_ROOT_DIR / "audit_logs").resolve()

# 2. Thư mục chuyên trách cho Media & Execution Artifacts (Videos, Screenshots, Timelines...)
AUDIT_MEDIAS_DIR = (AUDIT_ROOT_DIR / "audit_medias").resolve()

# Định tuyến AUDIT_DIR về AUDIT_MEDIAS_DIR cho các runner
AUDIT_DIR = AUDIT_MEDIAS_DIR

SCREENSHOT_DIR = (AUDIT_MEDIAS_DIR / "screenshots").resolve()
VIDEO_RECORD_DIR = (AUDIT_MEDIAS_DIR / "videos").resolve()
VIDEO_TEMP_DIR = (AUDIT_MEDIAS_DIR / "temp_videos").resolve()
VIDEO_WIDTH = int(os.getenv("RPA_VIDEO_WIDTH", "1280"))
VIDEO_HEIGHT = int(os.getenv("RPA_VIDEO_HEIGHT", "720"))

# Đường dẫn tài nguyên phục vụ kiểm thử và giao diện
SAMPLE_PAGE_PATH = (
    PROJECT_ROOT / "backend" / "tests" / "mock" / "sample_page.html"
).resolve()
FRONTEND_PORTAL_DIR = (PROJECT_ROOT / "frontend" / "portal").resolve()
