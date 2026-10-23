"""
Script quét toàn bộ GitOps repository và tái tạo bảng Mục lục Đồ thị phụ thuộc (dependency_links) trong Database.
Cách chạy:
    python scripts/init_dependencies.py
"""
import logging
import sys
from pathlib import Path

# Thêm thư mục gốc vào PYTHONPATH nếu cần
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core import config
from backend.app.domains.gitops.application.dependency_index_service import DependencyIndexService
from backend.app.infrastructure.database.session import SessionLocal, init_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("init_dependencies")


def main() -> None:
    logger.info("🚀 Đang kiểm tra và khởi tạo các bảng Database...")
    init_db()

    repo_path = Path(config.GITOPS_DIR)
    if not repo_path.exists():
        logger.error(f"❌ Không tìm thấy thư mục kịch bản GitOps: {repo_path.resolve()}")
        sys.exit(1)

    logger.info(f"🔍 Đang quét và tái tạo Mục lục Đồ thị Phụ thuộc GitOps từ: {repo_path.resolve()}")

    with SessionLocal() as db:
        stats = DependencyIndexService.reindex_all_repository(db=db, repo_path=repo_path)
        logger.info("=" * 70)
        logger.info("✅ HOÀN TẤT TÁI TẠO MỤC LỤC PHỤ THUỘC GITOPS TRONG DATABASE!")
        logger.info("=" * 70)
        logger.info(f"📁 Tổng số file kịch bản quét được: {stats.get('total_files_scanned', 0)}")
        logger.info("📊 Thống kê các thành phần kịch bản:")
        logger.info(f"   🔹 Blueprints:     {stats.get('blueprints_indexed', 0)}")
        logger.info(f"   🔹 Actions:        {stats.get('actions_indexed', 0)}")
        logger.info(f"   🔹 Steps:          {stats.get('steps_indexed', 0)}")
        logger.info(f"   🔹 Targets:        {stats.get('targets_indexed', 0)} (Object Repository)")
        logger.info(f"   🔹 Launch Configs: {stats.get('launch_configs_indexed', 0)}")
        logger.info(f"   ----------------------------------------")
        logger.info(f"   📌 Tổng số Callers: {stats.get('callers_indexed', 0)}")
        logger.info(f"🔗 Tổng số liên kết phụ thuộc đã tạo trong Database: {stats.get('links_created', 0)}")

        links_by_type = stats.get("links_by_type", {})
        if links_by_type:
            logger.info("📋 Chi tiết các liên kết phụ thuộc (Caller -> Callee):")
            for rel_name, count in sorted(links_by_type.items()):
                logger.info(f"   ➡️ {rel_name:<28}: {count}")
        logger.info("=" * 70)


if __name__ == "__main__":
    main()
