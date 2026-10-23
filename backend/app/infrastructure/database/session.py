import logging
from collections.abc import Generator
from contextlib import contextmanager

from backend.app.core import config
from backend.app.infrastructure.database.base_model import Base
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

logger = logging.getLogger(__name__)

# Khởi tạo SQLAlchemy Sync Engine
engine = create_engine(
    config.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
    echo=False,
)

# Factory tạo session đồng bộ
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def init_db() -> None:
    """
    Khởi tạo toàn bộ bảng trong cơ sở dữ liệu nếu chưa tồn tại.
    """
    try:
        import backend.app.infrastructure.database.models  # noqa: F401

        Base.metadata.create_all(bind=engine)

        # Đảm bảo các cột mới bổ sung được tự động migrate an toàn
        with engine.connect() as connection:
            if "postgresql" in str(engine.url):
                connection.execute(
                    text(
                        "ALTER TABLE plan_runs ADD COLUMN IF NOT EXISTS change_id VARCHAR(36) "
                        "REFERENCES changes(id) ON DELETE SET NULL;"
                    )
                )
                connection.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_plan_runs_change_id ON plan_runs (change_id);"
                    )
                )
                connection.execute(
                    text(
                        "ALTER TABLE plan_runs ADD COLUMN IF NOT EXISTS schedule_id VARCHAR(36) "
                        "REFERENCES schedules(id) ON DELETE SET NULL;"
                    )
                )
                connection.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_plan_runs_schedule_id ON plan_runs (schedule_id);"
                    )
                )
                connection.execute(
                    text(
                        "ALTER TABLE plan_runs ADD COLUMN IF NOT EXISTS batch_id VARCHAR(50);"
                    )
                )
                connection.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_plan_runs_batch_id ON plan_runs (batch_id);"
                    )
                )
                connection.commit()

        logger.info("✅ Khởi tạo các bảng Database thành công.")
    except Exception as e:
        logger.error(f"❌ Lỗi khởi tạo Database: {e}")
        raise


def check_db_connection() -> bool:
    """
    Kiểm tra kết nối tới cơ sở dữ liệu PostgreSQL.
    """
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.warning(f"⚠️ Không thể kết nối tới Database ({config.DATABASE_URL}): {e}")
        return False


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI Dependency để inject DB session vào router/controller.
    Tự động close session sau khi hoàn thành request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """
    Context manager tiện lợi để dùng trong worker, cron job hoặc script:

    with get_db_session() as db:
        db.query(...)
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def configure_test_engine(test_database_url: str):
    """Cho phép ghi đè engine để phục vụ Unit Test (SQLite RAM)"""
    global SessionLocal, engine
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        test_database_url,
        connect_args={"check_same_thread": False}
        if "sqlite" in test_database_url
        else {},
        poolclass=StaticPool if "sqlite" in test_database_url else None,
    )
    SessionLocal.configure(bind=engine)
