"""
Script tự động bóc tách (migrate) toàn bộ inline target trong các file Step
của GitOps repository (RPA_gitops) ra thành các file độc lập trong inventory/targets/,
đồng thời cập nhật lại trường target trong file Step trỏ sang dạng string reference.
Cách chạy:
    python scripts/migrate_inline_targets_to_inventory.py
"""
import logging
import sys
from pathlib import Path
from typing import Any

import yaml

# Thêm thư mục gốc vào PYTHONPATH nếu cần
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core import config

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("migrate_targets")


def derive_target_name_from_step(step_stem: str) -> str:
    """
    Sinh tên file target từ tên file step:
    STEP_CLICK_BUTTON -> TARGET_CLICK_BUTTON
    STEP_FILL_CUSTOMER_NAME -> TARGET_FILL_CUSTOMER_NAME
    CLICK_SIGNIN -> TARGET_CLICK_SIGNIN
    FILL_PASSWORD -> TARGET_FILL_PASSWORD
    """
    stem = step_stem.strip()
    if stem.startswith("STEP_"):
        stem = stem[len("STEP_") :]
    return f"TARGET_{stem}"


def derive_domain_prefix(rel_path: Path) -> str:
    """
    Trích xuất tiền tố domain (vd: domains/pizza hoặc domains/kanboard hoặc _system)
    từ relative path (vd: domains/pizza/steps/STEP_CLICK_BUTTON.yaml -> domains/pizza)
    """
    norm = str(rel_path).replace("\\", "/").lstrip("/")
    parts = norm.split("/")
    if parts[0] == "_system":
        return "_system"
    if parts[0] == "domains" and len(parts) >= 3:
        # domains/<name>
        return f"{parts[0]}/{parts[1]}"
    return "domains/general"


def migrate_repository_targets(repo_path: Path) -> dict[str, int]:
    stats = {"scanned_steps": 0, "migrated_targets": 0, "already_ref": 0, "no_target": 0}

    logger.info(f"🔍 Bắt đầu quét các file Step trong: {repo_path.resolve()}")

    step_files = sorted(
        [
            f
            for f in repo_path.rglob("*")
            if f.is_file()
            and f.suffix.lower() in (".yaml", ".yml", ".json")
            and "/steps/" in str(f).replace("\\", "/")
            and ".git" not in f.parts
        ]
    )

    for step_file in step_files:
        stats["scanned_steps"] += 1
        rel_path = step_file.relative_to(repo_path)
        content_str = step_file.read_text(encoding="utf-8")
        try:
            data = yaml.safe_load(content_str)
        except Exception as e:
            logger.warning(f"⚠️ Không thể parse file {rel_path}: {e}")
            continue

        if not isinstance(data, dict):
            continue

        raw_target = data.get("target")
        if not raw_target:
            stats["no_target"] += 1
            continue

        if isinstance(raw_target, str):
            stats["already_ref"] += 1
            logger.info(f"ℹ️ Step '{rel_path}' đã dùng reference target: '{raw_target}'")
            continue

        if not isinstance(raw_target, dict):
            continue

        # ĐÂY LÀ INLINE TARGET (DICT) -> CẦN BÓC TÁCH RA FILE RIÊNG
        domain_prefix = derive_domain_prefix(rel_path)
        step_stem = step_file.stem
        target_name = derive_target_name_from_step(step_stem)

        target_rel_dir = repo_path / Path(domain_prefix) / "inventory" / "targets"
        target_rel_dir.mkdir(parents=True, exist_ok=True)

        target_file_path = target_rel_dir / f"{target_name}.yaml"
        target_id = f"{domain_prefix}/inventory/targets/{target_name}"

        # Xây dựng schema chuẩn Enterprise Target
        target_content_dict: dict[str, Any] = {
            "target_id": target_id,
            "name": f"Target for {step_stem}",
            "description": f"Extracted enterprise object repository locator for step {step_stem}",
            "search_order": ["dom", "image", "ocr"],
            "timeout_ms": 5000,
        }

        # Sao chép các thuộc tính locator từ raw_target (dom, image, ocr, locator_strategy, protocol, v.v.)
        for k, v in raw_target.items():
            target_content_dict[k] = v

        # Ghi file Target mới
        with open(target_file_path, "w", encoding="utf-8") as f:
            yaml.dump(target_content_dict, f, sort_keys=False, allow_unicode=True)
        logger.info(f"✨ Đã tạo Target file: {target_file_path.relative_to(repo_path)}")

        # Cập nhật lại file Step: thay inline target thành chuỗi target_id
        data["target"] = target_id
        with open(step_file, "w", encoding="utf-8") as f:
            yaml.dump(data, f, sort_keys=False, allow_unicode=True)
        logger.info(f"🔄 Đã cập nhật Step: {rel_path} -> target: '{target_id}'")

        stats["migrated_targets"] += 1

    return stats


def main() -> None:
    repo_path = Path(config.GITOPS_DIR)
    if not repo_path.exists():
        logger.error(f"❌ Không tìm thấy thư mục GitOps: {repo_path.resolve()}")
        sys.exit(1)

    logger.info("=" * 70)
    logger.info("🚀 BẮT ĐẦU BÓC TÁCH INLINE TARGET SANG ENTERPRISE OBJECT REPOSITORY")
    logger.info("=" * 70)

    stats = migrate_repository_targets(repo_path)

    logger.info("=" * 70)
    logger.info("✅ HOÀN TẤT BÓC TÁCH TARGET:")
    logger.info(f"   - Tổng số Step đã quét: {stats['scanned_steps']}")
    logger.info(f"   - Số Target đã bóc tách thành công: {stats['migrated_targets']}")
    logger.info(f"   - Số Step đã là reference từ trước: {stats['already_ref']}")
    logger.info(f"   - Số Step không có target (goto, url...): {stats['no_target']}")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
