import json
import logging
from pathlib import Path
from typing import Any

import yaml
from backend.app.domains.compiler.domain.schemas.action import ActionSchema
from backend.app.domains.compiler.domain.schemas.blueprint import BlueprintSchema
from backend.app.domains.compiler.domain.schemas.steps.app.app_launch_config import (
    AppLaunchConfig,
)
from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
    AppTarget,
)
from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
    StepSchema,
)
from backend.app.domains.compiler.domain.schemas.steps.web.web_target import (
    WebTarget,
)
from backend.app.domains.gitops.application.dependency_index_service import (
    DependencyIndexService,
)
from backend.app.domains.gitops.application.pr_service import PullRequestService
from backend.app.domains.gitops.domain.models import (
    CreatePRRequest,
    StudioFileChangeItem,
)
from backend.app.domains.gitops.infrastructure.git_client import GitClient
from pydantic import TypeAdapter
from sqlalchemy.orm import Session

logger = logging.getLogger("gitops.scenario_service")

step_type_adapter = TypeAdapter(StepSchema)


class DependencyConflictError(Exception):
    """Lỗi khi cố gắng xóa một file kịch bản đang có các kịch bản khác phụ thuộc."""

    def __init__(self, message: str, callers: list[str]):
        super().__init__(message)
        self.message = message
        self.callers = callers


class ScenarioService:
    """
    Dịch vụ quản trị các kịch bản RPA (Blueprints, Actions, Steps) trong GitOps repository.
    Chịu trách nhiệm:
    - Liệt kê Blueprints, Actions, Steps kèm thông tin chi tiết và đồ thị phụ thuộc (callers).
    - Ràng buộc ID bất biến theo đường dẫn file (Immutable ID).
    - Kiểm tra phụ thuộc Fail-Fast 3 tầng khi Xóa (Step, Action, Blueprint Fallback).
    - Lịch sử phiên bản (Version History) và Revert an toàn qua Pull Request.
    """

    @staticmethod
    def extract_domain_from_path(rel_path_str: str) -> str:
        """Trích xuất domain từ relative path (vd: domains/pizza/actions/FILL_FORM.yaml -> pizza)"""
        norm = rel_path_str.replace("\\", "/").lstrip("/")
        parts = norm.split("/")
        if parts[0] == "_system":
            return "_system"
        if parts[0] == "domains" and len(parts) >= 3:
            # domain có thể lồng nhau, lấy các phần giữa 'domains' và 'blueprints/actions/steps/inventory'
            domain_parts = []
            for p in parts[1:]:
                if p in ("blueprints", "actions", "steps", "inventory"):
                    break
                domain_parts.append(p)
            return "/".join(domain_parts) if domain_parts else parts[1]
        return "GENERAL"

    @staticmethod
    def get_expected_id_from_path(rel_path_str: str) -> str:
        """Tính toán ID chuẩn bắt buộc của file theo đường dẫn (bỏ đuôi mở rộng)"""
        norm = rel_path_str.replace("\\", "/").lstrip("/")
        for ext in [".yaml", ".yml", ".json"]:
            if norm.endswith(ext):
                return norm[: -len(ext)]
        return norm

    @classmethod
    def get_all_domains(cls, repo_path: Path) -> list[str]:
        """Lấy danh sách tất cả các domain hiện có trong repo"""
        domains = set()
        if (repo_path / "_system").exists():
            domains.add("_system")

        domains_root = repo_path / "domains"
        if domains_root.exists():
            for p in domains_root.rglob("*"):
                if p.is_dir() and p.name in ("blueprints", "actions", "steps", "inventory"):
                    rel = p.parent.relative_to(domains_root)
                    dom_name = str(rel).replace("\\", "/")
                    if dom_name and dom_name != ".":
                        domains.add(dom_name)

        return sorted(list(domains))

    # =========================================================================
    # 1. LIỆT KÊ BLUEPRINTS
    # =========================================================================
    @classmethod
    def list_blueprints(
        cls, repo_path: Path, db: Session, domain_filter: str | None = None
    ) -> list[dict[str, Any]]:
        """
        Liệt kê danh sách Blueprints kèm cấu trúc chi tiết (actions bên trong)
        và danh sách các Blueprint khác đang dùng nó làm fallback.
        """
        results: list[dict[str, Any]] = []
        if not repo_path.exists():
            return results

        pattern_files = list(repo_path.rglob("**/blueprints/*.yaml")) + list(
            repo_path.rglob("**/blueprints/*.yml")
        )

        for file_path in pattern_files:
            if ".git" in file_path.parts:
                continue

            rel_path = str(file_path.relative_to(repo_path)).replace("\\", "/")
            domain = cls.extract_domain_from_path(rel_path)

            if domain_filter and domain != domain_filter and domain_filter != "ALL":
                continue

            try:
                content = file_path.read_text(encoding="utf-8")
                data = yaml.safe_load(content)
                if not isinstance(data, dict):
                    continue

                bp_id = data.get(
                    "blueprint_id", cls.get_expected_id_from_path(rel_path)
                )

                # Trích xuất danh sách actions bên trong để UI render dropdown
                actions_block = data.get("actions", {})
                init_steps = [
                    {
                        "name": s.get("name"),
                        "action_id": s.get("action_id"),
                        "stage": s.get("stage"),
                    }
                    for s in actions_block.get("init", [])
                    if isinstance(s, dict)
                ]
                process_steps = [
                    {
                        "name": s.get("name"),
                        "action_id": s.get("action_id"),
                        "stage": s.get("stage"),
                        "has_compensate": s.get("compensate") is not None,
                    }
                    for s in actions_block.get("process", [])
                    if isinstance(s, dict)
                ]
                end_steps = [
                    {
                        "name": s.get("name"),
                        "action_id": s.get("action_id"),
                        "stage": s.get("stage"),
                    }
                    for s in actions_block.get("end", [])
                    if isinstance(s, dict)
                ]

                # Kiểm tra phụ thuộc 3 tầng: Ai đang dùng Blueprint này làm fallback?
                callers_models, _ = DependencyIndexService.get_callers(
                    db, callee_id=bp_id
                )
                fallback_callers = [
                    c.caller_id for c in callers_models if c.caller_type == "BLUEPRINT"
                ]

                results.append(
                    {
                        "blueprint_id": bp_id,
                        "path": rel_path,
                        "domain": domain,
                        "description": data.get("description", ""),
                        "inputs": data.get("inputs", []),
                        "outputs": data.get("outputs", []),
                        "fallback_blueprint_id": data.get("fallback_blueprint_id"),
                        "classification": data.get("classification", {}),
                        "actions_summary": {
                            "init": init_steps,
                            "process": process_steps,
                            "end": end_steps,
                            "total_actions": len(init_steps)
                            + len(process_steps)
                            + len(end_steps),
                        },
                        "fallback_callers": fallback_callers,
                        "can_delete": len(fallback_callers) == 0,
                    }
                )
            except Exception as e:
                logger.warning(f"Lỗi đọc blueprint file {rel_path}: {e}")
                continue

        results.sort(key=lambda x: x["blueprint_id"])
        return results

    # =========================================================================
    # 2. LIỆT KÊ ACTIONS
    # =========================================================================
    @classmethod
    def list_actions(
        cls, repo_path: Path, db: Session, domain_filter: str | None = None
    ) -> list[dict[str, Any]]:
        """
        Liệt kê danh sách Actions kèm cấu trúc step bên trong và danh sách Blueprints đang gọi nó.
        """
        results: list[dict[str, Any]] = []
        if not repo_path.exists():
            return results

        pattern_files = list(repo_path.rglob("**/actions/*.yaml")) + list(
            repo_path.rglob("**/actions/*.yml")
        )

        for file_path in pattern_files:
            if ".git" in file_path.parts:
                continue

            rel_path = str(file_path.relative_to(repo_path)).replace("\\", "/")
            domain = cls.extract_domain_from_path(rel_path)

            if domain_filter and domain != domain_filter and domain_filter != "ALL":
                continue

            try:
                content = file_path.read_text(encoding="utf-8")
                data = yaml.safe_load(content)
                if not isinstance(data, dict):
                    continue

                act_id = data.get("action_id", cls.get_expected_id_from_path(rel_path))

                # Trích xuất steps bên trong
                raw_steps = data.get("steps", [])
                steps_summary = [
                    {
                        "step_order": s.get("step_order"),
                        "step_id": s.get("step_id"),
                        "is_commit": s.get("is_commit", False),
                        "assign_to": s.get("assign_to"),
                    }
                    for s in raw_steps
                    if isinstance(s, dict)
                ]

                # Ai đang gọi Action này? (Blueprints)
                callers_models, _ = DependencyIndexService.get_callers(
                    db, callee_id=act_id
                )
                callers = [c.caller_id for c in callers_models]

                results.append(
                    {
                        "action_id": act_id,
                        "path": rel_path,
                        "domain": domain,
                        "description": data.get("description", ""),
                        "inputs": data.get("inputs", []),
                        "outputs": data.get("outputs", []),
                        "steps_summary": steps_summary,
                        "total_steps": len(steps_summary),
                        "callers": callers,
                        "callers_count": len(callers),
                        "can_delete": len(callers) == 0,
                    }
                )
            except Exception as e:
                logger.warning(f"Lỗi đọc action file {rel_path}: {e}")
                continue

        results.sort(key=lambda x: x["action_id"])
        return results

    # =========================================================================
    # 3. LIỆT KÊ STEPS
    # =========================================================================
    @classmethod
    def list_steps(
        cls, repo_path: Path, db: Session, domain_filter: str | None = None
    ) -> list[dict[str, Any]]:
        """
        Liệt kê danh sách Steps nguyên tử kèm type và danh sách Actions đang gọi nó.
        """
        results: list[dict[str, Any]] = []
        if not repo_path.exists():
            return results

        pattern_files = (
            list(repo_path.rglob("**/steps/*.yaml"))
            + list(repo_path.rglob("**/steps/*.yml"))
            + list(repo_path.rglob("**/steps/*.json"))
        )

        seen_step_ids = set()
        for file_path in pattern_files:
            if ".git" in file_path.parts:
                continue

            rel_path = str(file_path.relative_to(repo_path)).replace("\\", "/")
            domain = cls.extract_domain_from_path(rel_path)

            if domain_filter and domain != domain_filter and domain_filter != "ALL":
                continue

            try:
                content = file_path.read_text(encoding="utf-8")
                data = yaml.safe_load(content)
                if not isinstance(data, dict):
                    continue

                st_id = data.get("step_id", cls.get_expected_id_from_path(rel_path))
                if st_id in seen_step_ids:
                    continue
                seen_step_ids.add(st_id)

                st_type = data.get("type", "unknown")

                # Ai đang gọi Step này? (Actions)
                callers_models, _ = DependencyIndexService.get_callers(
                    db, callee_id=st_id
                )
                callers = [c.caller_id for c in callers_models]

                # Tóm tắt cấu hình
                summary_target = (
                    data.get("target_url")
                    or data.get("url_pattern")
                    or str(data.get("locator_strategy", ""))
                    or data.get("input_value")
                    or ""
                )

                results.append(
                    {
                        "step_id": st_id,
                        "path": rel_path,
                        "domain": domain,
                        "type": st_type,
                        "description": data.get("description", ""),
                        "summary": summary_target,
                        "callers": callers,
                        "callers_count": len(callers),
                        "can_delete": len(callers) == 0,
                    }
                )
            except Exception as e:
                logger.warning(f"Lỗi đọc step file {rel_path}: {e}")
                continue

        results.sort(key=lambda x: x["step_id"])
        return results

    # =========================================================================
    # 4. LIỆT KÊ INVENTORY (TARGETS & LAUNCH_CONFIGS)
    # =========================================================================
    @classmethod
    def list_inventory(
        cls,
        repo_path: Path,
        db: Session,
        domain_filter: str | None = None,
        item_type: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Liệt kê danh sách Enterprise Object Repository (Targets và Launch Configs)
        kèm trạng thái callers và cờ can_delete.
        item_type có thể là: 'TARGET_WEB', 'TARGET_APP', 'LAUNCH_CONFIG' hoặc None.
        """
        results: list[dict[str, Any]] = []
        if not repo_path.exists():
            return results

        pattern_files = (
            list(repo_path.rglob("**/inventory/targets/*.yaml"))
            + list(repo_path.rglob("**/inventory/targets/*.yml"))
            + list(repo_path.rglob("**/inventory/targets/*.json"))
            + list(repo_path.rglob("**/inventory/launch_configs/*.yaml"))
            + list(repo_path.rglob("**/inventory/launch_configs/*.yml"))
            + list(repo_path.rglob("**/inventory/launch_configs/*.json"))
        )

        seen_ids = set()
        for file_path in pattern_files:
            if ".git" in file_path.parts:
                continue

            rel_path = str(file_path.relative_to(repo_path)).replace("\\", "/")
            domain = cls.extract_domain_from_path(rel_path)

            if domain_filter and domain != domain_filter and domain_filter != "ALL":
                continue

            try:
                content = file_path.read_text(encoding="utf-8")
                if file_path.suffix.lower() == ".json":
                    data = json.loads(content)
                else:
                    data = yaml.safe_load(content)

                if not isinstance(data, dict):
                    continue

                is_launch = "/inventory/launch_configs/" in rel_path
                expected_id = cls.get_expected_id_from_path(rel_path)
                item_id = str(data.get("config_id" if is_launch else "target_id") or expected_id).strip()

                if item_id in seen_ids:
                    continue
                seen_ids.add(item_id)

                if is_launch:
                    cat_type = "LAUNCH_CONFIG"
                    summary = (
                        data.get("app_path")
                        or data.get("process_name")
                        or data.get("url")
                        or ""
                    )
                else:
                    if "dom" in data or "search_order" in data or "image" in data:
                        cat_type = "TARGET_WEB"
                        dom = data.get("dom") or {}
                        summary = (
                            dom.get("css")
                            or dom.get("xpath")
                            or dom.get("text")
                            or (data.get("image") or {}).get("template_path")
                            or ""
                        )
                    else:
                        cat_type = "TARGET_APP"
                        summary = str(data.get("locator_strategy") or data.get("profile") or "")

                if item_type and item_type != "ALL" and cat_type != item_type:
                    continue

                # Tìm các callers (Step đang dùng target/launch_config này)
                callers_models, _ = DependencyIndexService.get_callers(
                    db, callee_id=item_id
                )
                callers = [c.caller_id for c in callers_models]

                results.append(
                    {
                        "item_id": item_id,
                        "path": rel_path,
                        "domain": domain,
                        "type": cat_type,
                        "name": data.get("name", ""),
                        "description": data.get("description", ""),
                        "summary": summary,
                        "callers": callers,
                        "callers_count": len(callers),
                        "can_delete": len(callers) == 0,
                    }
                )
            except Exception as e:
                logger.warning(f"Lỗi đọc inventory file {rel_path}: {e}")
                continue

        results.sort(key=lambda x: x["item_id"])
        return results

    # =========================================================================
    # 5. ĐỌC NỘI DUNG RAW & LỊCH SỬ PHIÊN BẢN (VERSION HISTORY)
    # =========================================================================
    @classmethod
    def get_scenario_raw_content(cls, repo_path: Path, rel_path: str) -> dict[str, Any]:
        """Đọc chuỗi raw text để load vào Monaco Editor khi bấm 'Sửa'"""
        clean_path = rel_path.replace("\\", "/").lstrip("/")
        file_path = repo_path / clean_path
        if not file_path.exists():
            raise FileNotFoundError(f"Kịch bản không tồn tại: {clean_path}")

        content_str = file_path.read_text(encoding="utf-8")
        expected_id = cls.get_expected_id_from_path(clean_path)

        return {
            "path": clean_path,
            "id": expected_id,
            "domain": cls.extract_domain_from_path(clean_path),
            "content": content_str,
        }

    @classmethod
    def get_scenario_history(
        cls, git_client: GitClient, rel_path: str, limit: int = 20
    ) -> list[dict[str, Any]]:
        """Lấy danh sách các commit trong quá khứ đã chỉnh sửa file này"""
        commits = git_client.get_file_history(rel_path=rel_path, limit=limit)
        return [
            {
                "sha": c.sha,
                "short_sha": c.sha[:7] if c.sha else "",
                "message": c.message,
                "author": c.author,
                "date": c.date.isoformat() if c.date else None,
            }
            for c in commits
        ]

    @classmethod
    def get_scenario_version_content(
        cls, git_client: GitClient, rel_path: str, commit_sha: str
    ) -> dict[str, Any]:
        """Đọc nội dung file tại một commit lịch sử để xem trước hoặc so sánh Diff"""
        clean_path = rel_path.replace("\\", "/").lstrip("/")
        content_str = git_client.show_file(commit_sha, clean_path)
        return {
            "path": clean_path,
            "commit_sha": commit_sha,
            "content": content_str,
        }

    @classmethod
    def revert_scenario_via_pr(
        cls,
        git_client: GitClient,
        pr_service: PullRequestService,
        rel_path: str,
        commit_sha: str,
        author: str = "Developer",
        comment: str | None = None,
    ) -> dict[str, Any]:
        """
        Revert file về commit cũ thông qua việc TẠO PULL REQUEST (status: OPEN).
        Tuyệt đối không đè trực tiếp lên main!
        """
        clean_path = rel_path.replace("\\", "/").lstrip("/")
        old_content = git_client.show_file(commit_sha, clean_path)
        ext = ".json" if clean_path.endswith(".json") else ".yaml"

        short_sha = commit_sha[:7]
        pr_title = f"Revert '{clean_path}' về version {short_sha}"
        pr_desc = (
            comment
            or f"Tự động tạo Pull Request để revert kịch bản '{clean_path}' về phiên bản tại commit {commit_sha}."
        )

        req = CreatePRRequest(
            title=pr_title,
            description=pr_desc,
            author=author,
            role="developer",
            files=[
                StudioFileChangeItem(
                    extension=ext,
                    content=old_content,
                )
            ],
        )

        pr = pr_service.create_pull_request(req)
        logger.info(
            f"🔄 Đã tạo PR #{pr.id} để revert file '{clean_path}' về commit {short_sha}"
        )
        return pr.model_dump()

    # =========================================================================
    # 5. LƯU (SAVE/UPDATE) & XÓA (DELETE) KÈM KIỂM TRA PHỤ THUỘC FAIL-FAST
    # =========================================================================
    @classmethod
    def save_scenario_file(
        cls,
        repo_path: Path,
        rel_path: str,
        content: str,
        is_new: bool,
        db: Session,
    ) -> dict[str, Any]:
        """
        Lưu nội dung kịch bản (Thêm mới hoặc Sửa):
        1. Kiểm tra pattern đường dẫn (**/blueprints/*.yaml, **/actions/*.yaml, **/steps/*.json).
        2. Ràng buộc bất biến: ID trong nội dung BẮT BUỘC TRÙNG 100% với đường dẫn bỏ đuôi.
        3. Kiểm tra Pydantic Schema.
        4. Ghi file và cập nhật dependency_links trong PostgreSQL.
        """
        clean_path = rel_path.replace("\\", "/").lstrip("/")
        target_file = repo_path / clean_path

        # 1. Kiểm tra pattern
        is_blueprint = (
            clean_path.endswith((".yaml", ".yml")) and "/blueprints/" in clean_path
        )
        is_action = clean_path.endswith((".yaml", ".yml")) and "/actions/" in clean_path
        is_step = clean_path.endswith((".yaml", ".yml", ".json")) and "/steps/" in clean_path
        is_target = clean_path.endswith((".yaml", ".yml", ".json")) and "/inventory/targets/" in clean_path
        is_launch_config = clean_path.endswith((".yaml", ".yml", ".json")) and "/inventory/launch_configs/" in clean_path

        if not (is_blueprint or is_action or is_step or is_target or is_launch_config):
            raise ValueError(
                f"❌ Đường dẫn file không hợp lệ: '{clean_path}'. "
                f"File phải thuộc một trong các pattern: **/blueprints/*.yaml, **/actions/*.yaml, **/steps/*.yaml, **/inventory/targets/*.yaml, **/inventory/launch_configs/*.yaml"
            )

        expected_id = cls.get_expected_id_from_path(clean_path)

        # 2. Parse nội dung
        try:
            if clean_path.endswith(".json"):
                data = json.loads(content)
            else:
                data = yaml.safe_load(content)
        except Exception as e:
            raise ValueError(f"❌ Lỗi cú pháp nội dung file: {e}") from e

        if not isinstance(data, dict):
            raise ValueError(
                "❌ Nội dung kịch bản phải là một dictionary/object hợp lệ."
            )

        # 3. Ràng buộc ID bất biến
        if is_blueprint:
            actual_id = data.get("blueprint_id")
            if actual_id != expected_id:
                raise ValueError(
                    f"❌ LỖI ĐỊNH DANH: blueprint_id trong file ('{actual_id}') không khớp với đường dẫn '{expected_id}'. "
                    f"Việc sửa đổi ID tự do bị cấm để bảo vệ toàn vẹn đồ thị phụ thuộc."
                )
            BlueprintSchema.model_validate(data)

        elif is_action:
            actual_id = data.get("action_id")
            if actual_id != expected_id:
                raise ValueError(
                    f"❌ LỖI ĐỊNH DANH: action_id trong file ('{actual_id}') không khớp với đường dẫn '{expected_id}'. "
                    f"Việc sửa đổi ID tự do bị cấm để bảo vệ toàn vẹn đồ thị phụ thuộc."
                )
            ActionSchema.model_validate(data)

        elif is_step:
            actual_id = data.get("step_id")
            if actual_id != expected_id:
                raise ValueError(
                    f"❌ LỖI ĐỊNH DANH: step_id trong file ('{actual_id}') không khớp với đường dẫn '{expected_id}'. "
                    f"Việc sửa đổi ID tự do bị cấm để bảo vệ toàn vẹn đồ thị phụ thuộc."
                )
            step_type_adapter.validate_python(data)

        elif is_target:
            actual_id = data.get("target_id")
            if actual_id and actual_id != expected_id:
                raise ValueError(
                    f"❌ LỖI ĐỊNH DANH: target_id trong file ('{actual_id}') không khớp với đường dẫn '{expected_id}'. "
                    f"Việc sửa đổi ID tự do bị cấm để bảo vệ toàn vẹn đồ thị phụ thuộc."
                )
            if not actual_id:
                data["target_id"] = expected_id

            if "dom" in data or "search_order" in data or "image" in data:
                WebTarget.model_validate(data)
            else:
                try:
                    AppTarget.model_validate(data)
                except Exception:
                    WebTarget.model_validate(data)

        elif is_launch_config:
            actual_id = data.get("config_id")
            if actual_id and actual_id != expected_id:
                raise ValueError(
                    f"❌ LỖI ĐỊNH DANH: config_id trong file ('{actual_id}') không khớp với đường dẫn '{expected_id}'. "
                    f"Việc sửa đổi ID tự do bị cấm để bảo vệ toàn vẹn đồ thị phụ thuộc."
                )
            if not actual_id:
                data["config_id"] = expected_id
            AppLaunchConfig.model_validate(data)

        # 4. Kiểm tra tồn tại
        if is_new and target_file.exists():
            raise FileExistsError(
                f"File '{clean_path}' đã tồn tại. Vui lòng dùng chức năng Sửa."
            )
        if not is_new and not target_file.exists():
            raise FileNotFoundError(f"File '{clean_path}' không tồn tại để sửa.")

        # 5. Ghi file (chuẩn hóa toàn bộ line endings thành \n để loại bỏ \r\r\n)
        target_file.parent.mkdir(parents=True, exist_ok=True)
        normalized_content = content.replace("\r\n", "\n").replace("\r", "\n")
        target_file.write_bytes(normalized_content.encode("utf-8"))

        # 6. Cập nhật PostgreSQL Dependency Index
        extracted = DependencyIndexService.extract_dependencies_from_dict(data)
        if extracted:
            caller_id, caller_type, callees = extracted
            DependencyIndexService.reindex_caller(db, caller_id, caller_type, callees)
            db.commit()

        return {
            "status": "success",
            "path": clean_path,
            "id": expected_id,
            "message": f"Đã lưu kịch bản '{clean_path}' thành công.",
        }

    @classmethod
    def delete_scenario_file(
        cls, repo_path: Path, rel_path: str, db: Session
    ) -> dict[str, Any]:
        """
        Xóa file kịch bản với cơ chế CHẶN XÓA PHỤ THUỘC 3 TẦNG:
        - Tầng Step: Chặn nếu có Action đang gọi.
        - Tầng Action: Chặn nếu có Blueprint đang gọi.
        - Tầng Blueprint: Chặn nếu có Blueprint khác đang dùng làm Fallback!
        """
        clean_path = rel_path.replace("\\", "/").lstrip("/")
        target_file = repo_path / clean_path
        if not target_file.exists():
            raise FileNotFoundError(f"Không tìm thấy file để xóa: '{clean_path}'")

        expected_id = cls.get_expected_id_from_path(clean_path)

        # Kiểm tra Dependency Links trên PostgreSQL
        callers_models, total = DependencyIndexService.get_callers(
            db, callee_id=expected_id
        )
        if total > 0:
            callers_list = [c.caller_id for c in callers_models]
            raise DependencyConflictError(
                f"❌ CHẶN XÓA FAIL-FAST: Không thể xóa '{expected_id}' vì đang có {total} kịch bản khác phụ thuộc vào nó: {callers_list}. "
                f"Vui lòng tháo gỡ phụ thuộc trước khi xóa.",
                callers=callers_list,
            )

        # Xóa file vật lý
        target_file.unlink()

        # Xóa index hai chiều của nó khỏi PostgreSQL (cả caller và callee)
        DependencyIndexService.remove_entity_index(db, expected_id)
        db.commit()

        logger.info(f"🗑️ Đã xóa file kịch bản '{clean_path}' và làm sạch index.")
        return {
            "status": "success",
            "path": clean_path,
            "id": expected_id,
            "message": f"Đã xóa kịch bản '{clean_path}' thành công.",
        }
