# conftest.py (Nằm ở thư mục gốc của project)
import sys
from pathlib import Path
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# 1. Thêm thư mục gốc vào sys.path để Python nhận diện được package `backend`
ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# 2. Import các thành phần từ backend/app/infrastructure/database/session.py
from backend.app.infrastructure.database.session import configure_test_engine, SessionLocal
from backend.app.infrastructure.database.base_model import Base
from backend.app.infrastructure.database import models  # Import để metadata nhận diện các bảng

# 3. Cấu hình SQLite In-Memory cho toàn bộ test suite
TEST_DATABASE_URL = "sqlite:///:memory:"
configure_test_engine(TEST_DATABASE_URL)

@pytest.fixture(scope="function")
def db_session():
    """
    Fixture tạo Database trên RAM trước mỗi bài test, 
    tự động dọn dẹp sạch sẽ sau khi test xong.
    """
    from backend.app.infrastructure.database.session import engine
    
    # Tạo toàn bộ bảng dựa trên SQLAlchemy Models đã định nghĩa
    Base.metadata.create_all(bind=engine)
    
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        # Xóa bảng để reset trạng thái cho test tiếp theo
        Base.metadata.drop_all(bind=engine)