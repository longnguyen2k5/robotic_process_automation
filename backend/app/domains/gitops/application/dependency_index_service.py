import json
import logging
from pathlib import Path
from typing import Any

import yaml
from backend.app.infrastructure.database.models import DependencyLinkModel
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

logger = logging.getLogger("gitops.dependency_index_service")


class DependencyIndexService:
    """
    Dịch vụ Mục lục Đồ thị Phụ thuộc (GitOps Dependency Graph Index).
    Quản lý ánh xạ hai chiều giữa caller (Blueprint / Action) và callee (Action / Step)
    trên PostgreSQL.
    """

    @staticmethod
    def normalize_id(raw_id: str | None) -> str:
        """
        Chuẩn hóa ID của thành phần kịch bản GitOps:
        - Xóa khoảng trắng 2 đầu
        - Đổi toàn bộ backslash '\\' thành slash '/'
        - Loại bỏ phần mở rộng (.yaml, .yml, .json) nếu có
        """
        if not raw_id:
            return ""
        norm = str(raw_id).strip().replace("\\", "/")
        for ext in [".yaml", ".yml", ".json"]:
            if norm.endswith(ext):
                norm = norm[:-len(ext)]
                break
        return norm

    @classmethod
    def extract_dependencies_from_dict(
        cls,
        data: dict[str, Any],
        fallback_id: str | None = None,
    ) -> tuple[str, str, list[tuple[str, str]]] | None:
        """
        Trích xuất (caller_id, caller_type, [(callee_id, callee_type), ...])
        từ dictionary đã parse của Blueprint, Action, Step, Target, hoặc LaunchConfig.
        """
        if not isinstance(data, dict):
            return None

        # 1. Trường hợp là Blueprint
        if "blueprint_id" in data or (fallback_id and "/blueprints/" in fallback_id):
            caller_id = str(data.get("blueprint_id") or fallback_id).strip()
            caller_type = "BLUEPRINT"
            callees: list[tuple[str, str]] = []

            # Lấy các actions từ init, process, end
            actions_dict = data.get("actions", {})
            if isinstance(actions_dict, dict):
                for section in ["init", "process", "end"]:
                    section_steps = actions_dict.get(section, [])
                    if isinstance(section_steps, list):
                        for step in section_steps:
                            if isinstance(step, dict):
                                act_id = step.get("action_id")
                                if act_id:
                                    callees.append((str(act_id).strip(), "ACTION"))
                                # Bù trừ compensate
                                comp = step.get("compensate")
                                if isinstance(comp, dict) and comp.get("action_id"):
                                    callees.append(
                                        (str(comp["action_id"]).strip(), "ACTION")
                                    )

            # Fallback Blueprint
            fallback_bp = data.get("fallback_blueprint_id")
            if fallback_bp:
                callees.append((str(fallback_bp).strip(), "BLUEPRINT"))

            # Loại bỏ duplicate callees giữ thứ tự
            unique_callees: list[tuple[str, str]] = []
            seen = set()
            for c_id, c_type in callees:
                if c_id not in seen:
                    seen.add(c_id)
                    unique_callees.append((c_id, c_type))

            return caller_id, caller_type, unique_callees

        # 2. Trường hợp là Action
        if "action_id" in data or (fallback_id and "/actions/" in fallback_id):
            caller_id = str(data.get("action_id") or fallback_id).strip()
            caller_type = "ACTION"
            callees: list[tuple[str, str]] = []

            # Steps
            steps = data.get("steps", [])
            if isinstance(steps, list):
                for step in steps:
                    if isinstance(step, dict):
                        st_id = step.get("step_id")
                        if st_id:
                            callees.append((str(st_id).strip(), "STEP"))
                        # Hỗ trợ Action gọi trực tiếp Target hoặc LaunchConfig trong step definition
                        t_val = step.get("target")
                        if t_val and isinstance(t_val, str):
                            callees.append((cls.normalize_id(t_val), "TARGET"))
                        l_cfg = step.get("launch_config") or step.get("config_file")
                        if l_cfg and isinstance(l_cfg, str):
                            callees.append((cls.normalize_id(l_cfg), "LAUNCH_CONFIG"))

            # Interceptors
            interceptors = data.get("interceptors", [])
            if isinstance(interceptors, list):
                for inc in interceptors:
                    if isinstance(inc, dict):
                        st_id = inc.get("step_id")
                        if st_id:
                            callees.append((str(st_id).strip(), "STEP"))
                        t_val = inc.get("target")
                        if t_val and isinstance(t_val, str):
                            callees.append((cls.normalize_id(t_val), "TARGET"))

            unique_callees = []
            seen = set()
            for c_id, c_type in callees:
                if c_id not in seen:
                    seen.add(c_id)
                    unique_callees.append((c_id, c_type))

            return caller_id, caller_type, unique_callees

        # 3. Trường hợp là Step
        if "step_id" in data or (fallback_id and "/steps/" in fallback_id):
            caller_id = str(data.get("step_id") or fallback_id).strip()
            caller_type = "STEP"
            callees: list[tuple[str, str]] = []

            # Target tham chiếu từ inventory/targets
            target_val = data.get("target")
            if target_val and isinstance(target_val, str):
                callees.append((cls.normalize_id(target_val), "TARGET"))

            # Launch config tham chiếu từ inventory/launch_configs
            launch_cfg = data.get("launch_config") or data.get("config_file")
            if launch_cfg and isinstance(launch_cfg, str):
                callees.append((cls.normalize_id(launch_cfg), "LAUNCH_CONFIG"))

            unique_callees = []
            seen = set()
            for c_id, c_type in callees:
                if c_id not in seen:
                    seen.add(c_id)
                    unique_callees.append((c_id, c_type))

            return caller_id, caller_type, unique_callees

        # 4. Trường hợp là Enterprise Target (Object Repository)
        if "target_id" in data or (fallback_id and "/inventory/targets/" in fallback_id):
            caller_id = cls.normalize_id(data.get("target_id") or fallback_id)
            caller_type = "TARGET"
            callees: list[tuple[str, str]] = []

            # Nếu target có image template tham chiếu assets
            img_dict = data.get("image")
            if isinstance(img_dict, dict) and img_dict.get("template_path"):
                callees.append((cls.normalize_id(img_dict["template_path"]), "ASSET"))

            return caller_id, caller_type, callees

        # 5. Trường hợp là Launch Config
        if "config_id" in data or (fallback_id and "/inventory/launch_configs/" in fallback_id):
            caller_id = cls.normalize_id(data.get("config_id") or fallback_id)
            caller_type = "LAUNCH_CONFIG"
            callees: list[tuple[str, str]] = []
            return caller_id, caller_type, callees

        return None

    @classmethod
    def extract_dependencies_from_file(
        cls, file_path: Path, repo_path: Path | None = None
    ) -> tuple[str, str, list[tuple[str, str]]] | None:
        """Đọc và parse file YAML/JSON để trích xuất dependencies"""
        if not file_path.exists():
            return None

        fallback_id = None
        if repo_path and repo_path in file_path.parents:
            try:
                rel = file_path.relative_to(repo_path)
                fallback_id = cls.normalize_id(str(rel))
            except Exception:
                pass

        try:
            content_str = file_path.read_text(encoding="utf-8")
            if file_path.suffix.lower() == ".json":
                data = json.loads(content_str)
            else:
                data = yaml.safe_load(content_str)

            return cls.extract_dependencies_from_dict(data, fallback_id=fallback_id)
        except Exception as e:
            logger.warning(f"Không thể trích xuất dependencies từ {file_path}: {e}")
            return None

    @classmethod
    def reindex_caller(
        cls,
        db: Session,
        caller_id: str,
        caller_type: str,
        callees: list[tuple[str, str]],
    ) -> int:
        """
        Thực hiện UPSERT index cho một caller_id:
        1. Xóa toàn bộ liên kết cũ của caller_id
        2. Chèn toàn bộ liên kết mới
        """
        # 1. Xóa cũ
        clean_caller = caller_id.strip()
        candidates = {clean_caller, cls.normalize_id(clean_caller)}
        db.execute(
            delete(DependencyLinkModel).where(
                DependencyLinkModel.caller_id.in_(candidates)
            )
        )

        # 2. Ghi mới
        inserted_count = 0
        for callee_id, callee_type in callees:
            link = DependencyLinkModel(
                caller_id=clean_caller,
                callee_id=callee_id.strip(),
                caller_type=caller_type,
                callee_type=callee_type,
            )
            db.add(link)
            inserted_count += 1

        db.flush()
        logger.info(
            f"🔄 Đã cập nhật index cho '{clean_caller}' ({caller_type}): {inserted_count} liên kết."
        )
        return inserted_count

    @classmethod
    def remove_caller_index(cls, db: Session, caller_id: str) -> None:
        """Xóa sạch index của một caller khi file bị xóa"""
        clean_caller = caller_id.strip()
        candidates = {clean_caller, cls.normalize_id(clean_caller)}
        db.execute(
            delete(DependencyLinkModel).where(
                DependencyLinkModel.caller_id.in_(candidates)
            )
        )
        db.flush()
        logger.info(f"🗑️ Đã xóa sạch index của caller '{clean_caller}'")

    @classmethod
    def remove_entity_index(cls, db: Session, entity_id: str) -> None:
        """
        Xóa triệt để toàn bộ liên kết liên quan đến entity_id cả 2 chiều:
        - Xóa khi entity đóng vai trò caller (caller_id == entity_id)
        - Xóa khi entity đóng vai trò callee (callee_id == entity_id)
        """
        clean_entity = entity_id.strip()
        candidates = {clean_entity, cls.normalize_id(clean_entity)}
        for ext in [".yaml", ".yml", ".json"]:
            candidates.add(f"{cls.normalize_id(clean_entity)}{ext}")

        db.execute(
            delete(DependencyLinkModel).where(
                (DependencyLinkModel.caller_id.in_(candidates))
                | (DependencyLinkModel.callee_id.in_(candidates))
            )
        )
        db.flush()
        logger.info(f"🗑️ Đã xóa sạch mọi liên kết hai chiều của entity '{clean_entity}'")

    @classmethod
    def reindex_pr_files(
        cls, db: Session, repo_path: Path, files_changed: list[str]
    ) -> dict[str, int]:
        """
        Reindex các file vừa được merge trong Pull Request.
        Hỗ trợ cả file sửa/thêm mới và file bị xóa.
        """
        stats = {"indexed": 0, "removed": 0}

        for rel_path_str in files_changed:
            file_path = repo_path / rel_path_str
            clean_id = cls.normalize_id(rel_path_str)

            if not file_path.exists():
                # File đã bị xóa khỏi Git -> Xóa sạch cả 2 chiều (caller và callee)
                cls.remove_entity_index(db, clean_id)
                stats["removed"] += 1
                continue

            extracted = cls.extract_dependencies_from_file(file_path, repo_path=repo_path)
            if extracted:
                caller_id, caller_type, callees = extracted
                cls.reindex_caller(db, caller_id, caller_type, callees)
                stats["indexed"] += 1

        db.commit()
        return stats

    @classmethod
    def reindex_all_repository(cls, db: Session, repo_path: Path) -> dict[str, Any]:
        """
        Quét toàn bộ GitOps repository để tạo lại toàn bộ bảng Mục lục dependency_links trong Database.
        Lập chỉ mục đầy đủ 4 tầng:
        - BLUEPRINT -> ACTION, BLUEPRINT (fallback)
        - ACTION -> STEP, TARGET, LAUNCH_CONFIG
        - STEP -> TARGET, LAUNCH_CONFIG
        - TARGET & LAUNCH_CONFIG catalog
        """
        stats: dict[str, Any] = {
            "total_files_scanned": 0,
            "callers_indexed": 0,
            "blueprints_indexed": 0,
            "actions_indexed": 0,
            "steps_indexed": 0,
            "targets_indexed": 0,
            "launch_configs_indexed": 0,
            "links_created": 0,
            "links_by_type": {},
        }

        # Xóa toàn bộ index cũ để tái tạo sạch sẽ
        db.execute(delete(DependencyLinkModel))

        for file_path in repo_path.rglob("*"):
            if not file_path.is_file():
                continue
            if ".git" in file_path.parts or ".gitops" in file_path.parts:
                continue
            if file_path.suffix.lower() not in [".yaml", ".yml", ".json"]:
                continue

            stats["total_files_scanned"] += 1
            extracted = cls.extract_dependencies_from_file(file_path, repo_path=repo_path)
            if extracted:
                caller_id, caller_type, callees = extracted

                if caller_type == "BLUEPRINT":
                    stats["blueprints_indexed"] += 1
                elif caller_type == "ACTION":
                    stats["actions_indexed"] += 1
                elif caller_type == "STEP":
                    stats["steps_indexed"] += 1
                elif caller_type == "TARGET":
                    stats["targets_indexed"] += 1
                elif caller_type == "LAUNCH_CONFIG":
                    stats["launch_configs_indexed"] += 1

                for callee_id, callee_type in callees:
                    link = DependencyLinkModel(
                        caller_id=caller_id,
                        callee_id=callee_id,
                        caller_type=caller_type,
                        callee_type=callee_type,
                    )
                    db.add(link)
                    stats["links_created"] += 1

                    rel_key = f"{caller_type}->{callee_type}"
                    stats["links_by_type"][rel_key] = (
                        stats["links_by_type"].get(rel_key, 0) + 1
                    )

                stats["callers_indexed"] += 1

        db.commit()
        logger.info(
            f"✅ Hoàn tất tái tạo Mục lục GitOps trong Database: {stats['callers_indexed']} callers, {stats['links_created']} liên kết."
        )
        return stats

    # =========================================================================
    # CÁC HÀM TRUY VẤN DÀNH CHO UI & IMPACT ANALYSIS
    # =========================================================================

    @classmethod
    def get_candidate_ids(cls, identifier: str) -> list[str]:
        """Tạo danh sách các định danh khả dĩ (chuẩn hóa, có đuôi, không đuôi) để query SQL không bao giờ trượt"""
        clean = identifier.strip()
        norm = cls.normalize_id(clean)
        candidates = {clean, norm}
        for ext in [".yaml", ".yml", ".json"]:
            candidates.add(f"{norm}{ext}")
        return list(candidates)

    @classmethod
    def get_callers(
        cls, db: Session, callee_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[list[DependencyLinkModel], int]:
        """
        Tìm tất cả các kịch bản đang gọi callee_id này (Impact Analysis từ Database).
        Hỗ trợ tìm kiếm theo cả ID chuẩn hóa và file extension.
        Câu SQL: SELECT * FROM dependency_links WHERE callee_id IN (:candidates)
        """
        candidates = cls.get_candidate_ids(callee_id)

        # Đếm tổng số
        total_stmt = (
            select(func.count())
            .select_from(DependencyLinkModel)
            .where(DependencyLinkModel.callee_id.in_(candidates))
        )
        total = db.scalar(total_stmt) or 0

        # Lấy danh sách có phân trang
        stmt = (
            select(DependencyLinkModel)
            .where(DependencyLinkModel.callee_id.in_(candidates))
            .order_by(DependencyLinkModel.caller_id.asc())
            .offset(offset)
            .limit(limit)
        )
        results = list(db.scalars(stmt).all())
        return results, total

    @classmethod
    def has_callers(cls, db: Session, callee_id: str) -> bool:
        """Kiểm tra nhanh xem callee_id có bất kỳ ai phụ thuộc vào nó trong Database không (dùng cho can_delete)"""
        candidates = cls.get_candidate_ids(callee_id)
        stmt = (
            select(func.count())
            .select_from(DependencyLinkModel)
            .where(DependencyLinkModel.callee_id.in_(candidates))
        )
        total = db.scalar(stmt) or 0
        return total > 0

    @classmethod
    def get_callees(
        cls, db: Session, caller_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[list[DependencyLinkModel], int]:
        """
        Tìm tất cả các thành phần mà caller_id này đang phụ thuộc vào (từ Database).
        """
        candidates = cls.get_candidate_ids(caller_id)

        total_stmt = (
            select(func.count())
            .select_from(DependencyLinkModel)
            .where(DependencyLinkModel.caller_id.in_(candidates))
        )
        total = db.scalar(total_stmt) or 0

        stmt = (
            select(DependencyLinkModel)
            .where(DependencyLinkModel.caller_id.in_(candidates))
            .order_by(DependencyLinkModel.callee_id.asc())
            .offset(offset)
            .limit(limit)
        )
        results = list(db.scalars(stmt).all())
        return results, total

    @classmethod
    def get_step_inventory_dependencies(
        cls, db: Session, step_id: str
    ) -> dict[str, list[str]]:
        """
        Lấy trực tiếp từ Database các Targets và LaunchConfigs mà Step đang phụ thuộc vào,
        HOÀN TOÀN KHÔNG CẦN LOAD FILE.
        """
        callees, _ = cls.get_callees(db, caller_id=step_id, limit=100)
        targets = [c.callee_id for c in callees if c.callee_type == "TARGET"]
        launch_configs = [c.callee_id for c in callees if c.callee_type == "LAUNCH_CONFIG"]
        return {
            "targets": targets,
            "launch_configs": launch_configs,
        }

    @classmethod
    def get_dependency_graph(
        cls, db: Session, root_id: str | None = None
    ) -> dict[str, Any]:
        """
        Xuất toàn bộ đồ thị phụ thuộc (Nodes & Edges) để UI vẽ sơ đồ trực quan.
        """
        stmt = select(DependencyLinkModel)
        if root_id:
            candidates = cls.get_candidate_ids(root_id)
            stmt = stmt.where(
                (DependencyLinkModel.caller_id.in_(candidates))
                | (DependencyLinkModel.callee_id.in_(candidates))
            )

        links = list(db.scalars(stmt).all())

        nodes_dict: dict[str, dict[str, str]] = {}
        edges: list[dict[str, str]] = []

        for link in links:
            if link.caller_id not in nodes_dict:
                nodes_dict[link.caller_id] = {
                    "id": link.caller_id,
                    "type": link.caller_type,
                }
            if link.callee_id not in nodes_dict:
                nodes_dict[link.callee_id] = {
                    "id": link.callee_id,
                    "type": link.callee_type,
                }
            edges.append(
                {
                    "source": link.caller_id,
                    "target": link.callee_id,
                    "relationship": f"{link.caller_type}->{link.callee_type}",
                }
            )

        return {
            "nodes": list(nodes_dict.values()),
            "edges": edges,
            "total_nodes": len(nodes_dict),
            "total_edges": len(edges),
        }

