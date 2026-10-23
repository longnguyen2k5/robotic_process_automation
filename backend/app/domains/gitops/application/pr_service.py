import json
import yaml
import logging
import re
import threading
import time
from datetime import datetime
from pathlib import Path

from backend.app.domains.gitops.application.branch_service import BranchService
from backend.app.domains.gitops.application.commit_service import CommitService
from backend.app.domains.gitops.domain.exceptions import (
    SchemaValidationError,
    GitOpsPermissionError,
    PRAlreadyReviewedError,
    PRNotFoundError,
)
from backend.app.domains.gitops.domain.models import (
    FileChangeItem,
    CreatePRRequest,
    PRStatus,
    PullRequest,
    ReviewPRRequest,
)
from backend.app.domains.gitops.infrastructure.git_client import GitClient

logger = logging.getLogger("gitops.pr_service")

class PullRequestService:
    def __init__(self, commit_service: CommitService, branch_service: BranchService, git_client: GitClient, repo_path: Path):
        self.commit_service = commit_service
        self.branch_service = branch_service
        self.git_client = git_client
        self.storage_path = repo_path
        self._prs_file = repo_path / ".gitops" / "prs.json"
        self._pr_lock = threading.Lock()
        self._init_storage()

    def _init_storage(self):
        self._prs_file.parent.mkdir(parents=True, exist_ok=True)
        if not self._prs_file.exists():
            with open(self._prs_file, "w", encoding="utf-8") as f:
                json.dump([], f)

    def _load_prs_raw(self) -> list[dict]:
        if not self._prs_file.exists():
            return []
        try:
            with open(self._prs_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except json.JSONDecodeError:
            return []

    def _save_prs_raw(self, data: list[dict]):
        with open(self._prs_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    def _generate_branch_name(self, author: str, pr_title: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9]+", "-", pr_title.lower()).strip("-")[:20] or "change"
        author_clean = re.sub(r"[^a-zA-Z0-9]+", "", author.lower()) or "dev"
        timestamp = int(time.time())
        return f"feature/{author_clean}_{slug}_{timestamp}"

    # =========================================================================
    # PUBLIC PR OPERATIONS
    # =========================================================================

    def create_pull_request(self, request: CreatePRRequest) -> PullRequest:
        """
        Tạo Pull Request mới:
        1. Tự động sinh tên nhánh nếu chưa có.
        2. Tạo feature branch từ main.
        3. Ghi file và commit cô lập lên feature branch (bảo vệ main).
        4. Lưu thông tin PR với status OPEN.
        """
        with self._pr_lock:
            prs = self._load_prs_raw()
            new_id = len(prs) + 1

            # Xác định branch name
            branch_name = request.branch_name
            if not branch_name:
                branch_name = self._generate_branch_name(request.author, request.title)
            else:
                # Đảm bảo mỗi feature branch luôn có hậu tố timestamp để cô lập hoàn toàn
                branch_stripped = branch_name.strip()
                if not re.search(r"_\d{9,12}$", branch_stripped):
                    branch_name = f"{branch_stripped}_{int(time.time())}"

            clean_branch = self.branch_service.validate_branch_name(branch_name)

            # 1. Đảm bảo nhánh luôn mới (Fresh from main)
            is_branch_used_by_open_pr = any(
                p.get("source_branch") == clean_branch and p.get("status") == PRStatus.OPEN.value
                for p in prs
            )

            if is_branch_used_by_open_pr:
                # Nếu nhánh này đang được một PR khác sử dụng, tạo nhánh riêng biệt
                clean_branch = f"{clean_branch}_{int(time.time())}"
                self.git_client.create_branch(clean_branch, base_branch="main")
            elif self.git_client.branch_exists(clean_branch):
                # Nhánh đã tồn tại nhưng không thuộc PR nào đang OPEN (zombie branch từ PR cũ)
                # -> Reset/tái tạo lại từ đỉnh 'main' mới nhất để tránh mang commit cũ
                logger.info(
                    f"🔄 Nhánh '{clean_branch}' đã tồn tại nhưng không thuộc PR OPEN nào. "
                    f"Tái tạo nhánh từ 'main' mới nhất."
                )
                current_branch = self.git_client.get_current_branch()
                if current_branch == clean_branch:
                    self.git_client._run_git(["checkout", "main"])
                self.git_client.delete_branch(clean_branch, force=True)
                self.git_client.create_branch(clean_branch, base_branch="main")
            else:
                self.git_client.create_branch(clean_branch, base_branch="main")

            # 2. Extract IDs and Construct File Paths
            processed_files: list[FileChangeItem] = []
            for file_item in request.files:
                ext = file_item.extension
                content = file_item.content
                
                # Parse to extract ID
                try:
                    if ext == ".json":
                        if isinstance(content, str):
                            obj = json.loads(content)
                        else:
                            obj = content
                    else:
                        if isinstance(content, str):
                            obj = yaml.safe_load(content)
                        else:
                            obj = content
                            
                    if not isinstance(obj, dict):
                        raise SchemaValidationError("Nội dung file không hợp lệ (không phải object/dict).")
                        
                    file_id = (
                        obj.get("action_id")
                        or obj.get("blueprint_id")
                        or obj.get("step_id")
                        or obj.get("target_id")
                        or obj.get("config_id")
                        or obj.get("id")
                    )
                    if not file_id or not isinstance(file_id, str):
                        raise SchemaValidationError(f"Không tìm thấy ID hợp lệ trong file {ext}.")
                        
                    # Prevent directory traversal
                    if ".." in file_id:
                        raise SchemaValidationError("ID không được chứa ký tự '..'.")
                        
                    # Clean up ID and construct path
                    clean_id = file_id.strip().lstrip("/\\")
                    path = f"{clean_id}{ext}" if not clean_id.endswith(ext) else clean_id

                    # 2.1 Cương quyết kiểm tra Schema trước khi cho phép tạo PR
                    if "blueprint_id" in obj:
                        from backend.app.domains.compiler.domain.schemas.blueprint import (
                            BlueprintSchema,
                        )
                        try:
                            BlueprintSchema.model_validate(obj)
                        except Exception as val_err:
                            raise SchemaValidationError(
                                f"Lỗi cú pháp/schema Blueprint '{clean_id}': {val_err}"
                            ) from val_err
                    elif "action_id" in obj:
                        from backend.app.domains.compiler.domain.schemas.action import (
                            ActionSchema,
                        )
                        try:
                            ActionSchema.model_validate(obj)
                        except Exception as val_err:
                            raise SchemaValidationError(
                                f"Lỗi cú pháp/schema Action '{clean_id}': {val_err}"
                            ) from val_err
                    elif "step_id" in obj:
                        from backend.app.domains.compiler.domain.schemas.steps.core_steps import (
                            StepSchema,
                        )
                        from pydantic import TypeAdapter
                        try:
                            TypeAdapter(StepSchema).validate_python(obj)
                        except Exception as val_err:
                            raise SchemaValidationError(
                                f"Lỗi cú pháp/schema Step '{clean_id}': {val_err}"
                            ) from val_err
                    elif "target_id" in obj:
                        from backend.app.domains.compiler.domain.schemas.steps.web.web_target import (
                            WebTarget,
                        )
                        from backend.app.domains.compiler.domain.schemas.steps.app.app_target import (
                            AppTarget,
                        )
                        try:
                            if "dom" in obj or "search_order" in obj or "image" in obj:
                                WebTarget.model_validate(obj)
                            else:
                                try:
                                    AppTarget.model_validate(obj)
                                except Exception:
                                    WebTarget.model_validate(obj)
                        except Exception as val_err:
                            raise SchemaValidationError(
                                f"Lỗi cú pháp/schema Target '{clean_id}': {val_err}"
                            ) from val_err
                    elif "config_id" in obj:
                        from backend.app.domains.compiler.domain.schemas.steps.app.app_launch_config import (
                            AppLaunchConfig,
                        )
                        try:
                            AppLaunchConfig.model_validate(obj)
                        except Exception as val_err:
                            raise SchemaValidationError(
                                f"Lỗi cú pháp/schema LaunchConfig '{clean_id}': {val_err}"
                            ) from val_err
                    
                    processed_files.append(
                        FileChangeItem(
                            path=path,
                            content=content,
                            change_type=file_item.change_type
                        )
                    )
                except Exception as e:
                    if isinstance(e, SchemaValidationError):
                        raise e
                    raise SchemaValidationError(f"Lỗi phân tích nội dung file {ext}: {str(e)}")

            # 3. Commit file lên feature branch
            commit_msg = f"[{request.title}] by {request.author}\n\n{request.description}".strip()
            self.commit_service.save_and_commit(
                branch_name=clean_branch,
                files=processed_files,
                commit_message=commit_msg,
                author_name=request.author,
            )

            # 4. Tạo đối tượng PR
            now = datetime.now()
            pr_data = {
                "id": new_id,
                "title": request.title,
                "description": request.description,
                "source_branch": clean_branch,
                "target_branch": "main",
                "author": request.author,
                "role": request.role,
                "status": PRStatus.OPEN.value,
                "created_at": now.isoformat(),
                "updated_at": now.isoformat(),
                "reviewed_by": None,
                "reviewed_at": None,
                "review_comment": None,
                "merge_commit_sha": None,
                "files_changed": [f.path for f in processed_files],
            }

            prs.append(pr_data)
            self._save_prs_raw(prs)

            logger.info(f" Đã tạo Pull Request #{new_id}: '{request.title}' từ nhánh '{clean_branch}'")
            return PullRequest(**pr_data)

    def list_prs(self, status: str | PRStatus | None = None) -> list[PullRequest]:
        """Liệt kê danh sách PRs, có thể lọc theo trạng thái."""
        with self._pr_lock:
            prs = self._load_prs_raw()
            results: list[PullRequest] = []
            for item in prs:
                if status:
                    target_status = status.value if isinstance(status, PRStatus) else str(status).upper()
                    if item.get("status") != target_status:
                        continue
                results.append(PullRequest(**item))
            results.sort(key=lambda x: x.id, reverse=True)
            return results

    def get_pr(self, pr_id: int) -> PullRequest:
        """Lấy thông tin chi tiết một PR."""
        with self._pr_lock:
            prs = self._load_prs_raw()
            for item in prs:
                if item["id"] == pr_id:
                    return PullRequest(**item)
            raise PRNotFoundError(f"Không tìm thấy Pull Request #{pr_id}.")

    def get_pr_diff(self, pr_id: int) -> dict:
        """Lấy Git diff chi tiết giữa feature branch của PR và main mà không checkout."""
        pr = self.get_pr(pr_id)

        # Nếu branch vẫn còn tồn tại → diff bình thường
        if self.git_client.branch_exists(pr.source_branch):
            raw_diff = self.git_client.get_diff(pr.target_branch, pr.source_branch)
            changed_files = self.git_client.get_diff_files(pr.target_branch, pr.source_branch)
            head_ref = pr.source_branch
        elif pr.merge_commit_sha:
            # Branch đã bị xóa sau merge → lấy diff từ merge commit
            raw_diff = self.git_client.get_commit_diff(pr.merge_commit_sha)
            changed_files = self.git_client.get_commit_diff_files(pr.merge_commit_sha)
            head_ref = pr.merge_commit_sha
        else:
            # Branch đã bị xóa và không có merge commit (PR rejected hoặc lỗi)
            raw_diff = ""
            changed_files = pr.files_changed or []
            head_ref = None

        file_diffs = []
        for file_path in changed_files:
            old_content = ""
            new_content = ""
            diff_patch = ""

            # 1. Đọc nội dung cũ từ target_branch (main)
            try:
                old_content = self.git_client.show_file(pr.target_branch, file_path)
            except Exception:
                old_content = ""

            # 2. Đọc nội dung mới từ head_ref (source_branch hoặc merge_commit_sha)
            if head_ref:
                try:
                    new_content = self.git_client.show_file(head_ref, file_path)
                except Exception:
                    new_content = ""

            # 3. Phân loại thay đổi
            if not old_content and new_content:
                change_type = "added"
            elif old_content and not new_content:
                change_type = "deleted"
            else:
                change_type = "modified"

            # 4. Trích xuất diff patch riêng cho từng file
            if head_ref:
                try:
                    if self.git_client.branch_exists(pr.source_branch):
                        res = self.git_client._run_git(
                            ["diff", f"{pr.target_branch}...{pr.source_branch}", "--", file_path],
                            check=False,
                        )
                        diff_patch = res.stdout
                    elif pr.merge_commit_sha:
                        res = self.git_client._run_git(
                            ["show", "--format=", "--patch", pr.merge_commit_sha, "--", file_path],
                            check=False,
                        )
                        diff_patch = res.stdout
                except Exception:
                    diff_patch = ""

            file_diffs.append({
                "file_path": file_path,
                "change_type": change_type,
                "old_content": old_content,
                "new_content": new_content,
                "diff_patch": diff_patch,
            })

        return {
            "pull_request": pr,
            "raw_diff": raw_diff,
            "changed_files": changed_files,
            "file_diffs": file_diffs,
        }

    def review_pull_request(self, pr_id: int, request: ReviewPRRequest) -> PullRequest:
        """Review PR (Approve / Reject)."""
        with self._pr_lock:
            prs = self._load_prs_raw()
            target_pr = None
            
            for item in prs:
                if item["id"] == pr_id:
                    if item["status"] != PRStatus.OPEN.value:
                        raise PRAlreadyReviewedError(f"PR #{pr_id} đã đóng (trạng thái {item['status']}).")
                    
                    action_upper = request.action.strip().upper()
                    if action_upper == "APPROVE":
                        role = (request.reviewer_role or "").strip().lower()
                        if role not in ["lead_reviewer", "admin"]:
                            raise GitOpsPermissionError(
                                f"Chỉ 'lead_reviewer' hoặc 'admin' mới được phép approve và merge PR. Quyền hiện tại: '{request.reviewer_role}'."
                            )
                        item["status"] = PRStatus.MERGED.value
                        
                        # Merge nhánh feature vào main
                        merge_sha = self.git_client.merge_branch_to_main(
                            source_branch=item["source_branch"],
                            reviewer_name=request.reviewer or "System",
                        )
                        item["merge_commit_sha"] = merge_sha
                        
                    elif action_upper == "REJECT":
                        item["status"] = PRStatus.REJECTED.value
                    else:
                        raise ValueError("Hành động review không hợp lệ. Phải là 'APPROVE' hoặc 'REJECT'.")

                    item["reviewed_by"] = request.reviewer
                    item["review_comment"] = request.comment
                    item["reviewed_at"] = datetime.now().isoformat()
                    item["updated_at"] = datetime.now().isoformat()
                    
                    target_pr = item
                    break

            if not target_pr:
                raise PRNotFoundError(f"Không tìm thấy Pull Request #{pr_id}.")

            self._save_prs_raw(prs)
            logger.info(f" Đã {request.action} Pull Request #{pr_id} bởi {request.reviewer}.")
            
            # Nếu merged thành công, dọn dẹp branch và cập nhật PostgreSQL Dependency Index
            if target_pr["status"] == PRStatus.MERGED.value:
                try:
                    self.git_client.delete_branch(target_pr["source_branch"])
                    logger.info(f" Đã dọn dẹp nhánh {target_pr['source_branch']}")
                except Exception as e:
                    logger.warning(f" Không thể xóa nhánh {target_pr['source_branch']}: {e}")

                try:
                    from backend.app.domains.gitops.application.dependency_index_service import (
                        DependencyIndexService,
                    )
                    from backend.app.infrastructure.database.session import (
                        get_db_session,
                    )

                    with get_db_session() as db:
                        DependencyIndexService.reindex_pr_files(
                            db=db,
                            repo_path=self.storage_path,
                            files_changed=target_pr.get("files_changed", []),
                        )
                    logger.info(
                        f"✅ Đã cập nhật PostgreSQL Dependency Index cho PR #{pr_id}."
                    )
                except Exception as idx_err:
                    logger.warning(
                        f"⚠️ Không thể cập nhật Dependency Index cho PR #{pr_id}: {idx_err}"
                    )
                    
            return PullRequest(**target_pr)
