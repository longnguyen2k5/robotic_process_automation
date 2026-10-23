import json
import logging
import os
import subprocess
import tempfile
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

from backend.app.domains.gitops.domain.exceptions import (
    BranchExistsError,
    BranchNotFoundError,
    GitExecutionError,
    GitFileNotFoundError,
    PRMergeConflictError,
    ProtectedBranchError,
)
from backend.app.domains.gitops.domain.models import (
    BranchInfo,
    FileChangeItem,
    FileChangeType,
    FileTreeItem,
    GitCommitInfo,
)

logger = logging.getLogger("gitops.git_client")


class GitClient:
    """
    Tương tác với Git Repository an toàn và độc lập:
    - Đọc file / file tree / diff hoàn toàn không checkout (dùng git show, git ls-tree, git diff).
    - Ghi file / commit cô lập tuyệt đối bằng `TemporaryDirectory` + `git worktree`.
    - Bảo vệ nhánh main khỏi các thao tác ghi đè trực tiếp.
    """

    PROTECTED_BRANCHES = {"main", "master"}

    def __init__(self, repo_path: str | Path):
        self.repo_path = Path(repo_path).resolve()
        self._lock = threading.Lock()
        self._ensure_repo_initialized()

    def _ensure_repo_initialized(self):
        """Khởi tạo Git repo nếu thư mục chưa phải là Git repository."""
        if not (self.repo_path / ".git").exists():
            self.repo_path.mkdir(parents=True, exist_ok=True)
            self._run_git(["init", "-b", "main"])
            # Cấu hình core.autocrlf=false để tránh lỗi \r\r\n trên Windows
            self._run_git(["config", "core.autocrlf", "false"])
            # Thiết lập .gitattributes ép buộc eol=lf
            gitattributes_file = self.repo_path / ".gitattributes"
            if not gitattributes_file.exists():
                gitattributes_file.write_bytes(b"* text=auto eol=lf\n")
            # Tạo initial commit nếu repo rỗng
            readme_file = self.repo_path / "README.md"
            if not readme_file.exists():
                readme_file.write_bytes(b"# RPA GitOps Repository\n")
            self._run_git(["add", "-A"])
            self._run_git(
                [
                    "-c", "user.name=System",
                    "-c", "user.email=system@rpa.local",
                    "commit", "-m", "Initial commit",
                ]
            )
        else:
            # Đảm bảo repo hiện tại luôn có core.autocrlf=false
            try:
                self._run_git(["config", "core.autocrlf", "false"])
            except Exception:
                pass

    def _run_git(
        self,
        args: list[str],
        cwd: Path | None = None,
        check: bool = True,
    ) -> subprocess.CompletedProcess:
        """Thực thi một lệnh git subprocess an toàn với UTF-8 encoding."""
        working_dir = cwd or self.repo_path
        cmd = ["git"] + args
        try:
            res = subprocess.run(
                cmd,
                cwd=str(working_dir),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if check and res.returncode != 0:
                raise GitExecutionError(
                    f"Lệnh Git thất bại: {' '.join(cmd)}\nStderr: {res.stderr.strip()}"
                )
            return res
        except Exception as e:
            if isinstance(e, GitExecutionError):
                raise
            raise GitExecutionError(f"Lỗi khi thực thi lệnh Git: {str(e)}")

    # =========================================================================
    # CÁC HÀM ĐỌC DỮ LIỆU (KHÔNG CHECKOUT - KHÔNG RACE CONDITION)
    # =========================================================================

    def get_current_branch(self) -> str:
        """Lấy tên nhánh hiện tại của working directory."""
        res = self._run_git(["branch", "--show-current"])
        return res.stdout.strip() or "main"

    def list_branches(self) -> list[str]:
        """Liệt kê tất cả các local branches."""
        res = self._run_git(["branch", "--list", "--format=%(refname:short)"])
        branches = [b.strip() for b in res.stdout.splitlines() if b.strip()]
        return branches if branches else ["main"]

    def branch_exists(self, branch_name: str) -> bool:
        """Kiểm tra một nhánh có tồn tại hay không."""
        res = self._run_git(["show-ref", "--verify", f"refs/heads/{branch_name}"], check=False)
        return res.returncode == 0

    def get_branch_info(self, branch_name: str) -> BranchInfo:
        """Lấy thông tin chi tiết của một nhánh (Commit SHA, Message, Date)."""
        if not self.branch_exists(branch_name):
            raise BranchNotFoundError(f"Nhánh '{branch_name}' không tồn tại.")

        res = self._run_git(
            ["log", "-1", "--format=%H|%s|%cI", branch_name]
        )
        output = res.stdout.strip()
        if not output:
            return BranchInfo(
                name=branch_name,
                commit_sha="",
                is_protected=branch_name in self.PROTECTED_BRANCHES,
                commit_message="",
            )

        parts = output.split("|", 2)
        sha = parts[0]
        msg = parts[1] if len(parts) > 1 else ""
        date_str = parts[2] if len(parts) > 2 else None

        commit_date = None
        if date_str:
            try:
                commit_date = datetime.fromisoformat(date_str)
            except Exception:
                commit_date = None

        return BranchInfo(
            name=branch_name,
            commit_sha=sha,
            is_protected=branch_name in self.PROTECTED_BRANCHES,
            commit_message=msg,
            commit_date=commit_date,
        )

    def show_file(self, branch: str, rel_path: str) -> str:
        """
        Đọc nội dung file từ Git Blob Object trực tiếp trong RAM (git show).
        Tuyệt đối không checkout hay đụng tới working tree.
        """
        clean_path = rel_path.replace("\\", "/").lstrip("/")
        res = self._run_git(["show", f"{branch}:{clean_path}"], check=False)

        if res.returncode != 0:
            if "does not exist" in res.stderr or "fatal: path" in res.stderr or "exists on disk, but not in" in res.stderr:
                raise GitFileNotFoundError(
                    f"File '{clean_path}' không tồn tại trên nhánh '{branch}'."
                )
            raise GitExecutionError(f"Không thể đọc file qua git show: {res.stderr.strip()}")

        return res.stdout

    def list_tree(self, branch: str = "main") -> list[FileTreeItem]:
        """
        Liệt kê toàn bộ file tree của một branch thông qua `git ls-tree`.
        Không checkout working tree.
        """
        if not self.branch_exists(branch):
            raise BranchNotFoundError(f"Nhánh '{branch}' không tồn tại.")

        res = self._run_git(["ls-tree", "-r", "-l", branch])
        items: list[FileTreeItem] = []

        for line in res.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            # Format git ls-tree -r -l: <mode> <type> <object> <size>    <path>
            parts = line.split(maxsplit=4)
            if len(parts) >= 5:
                obj_type = parts[1]
                size_str = parts[3].strip()
                path_str = parts[4].strip()
                size = int(size_str) if size_str.isdigit() else None
                items.append(
                    FileTreeItem(
                        path=path_str,
                        type="file" if obj_type == "blob" else "dir",
                        size=size,
                    )
                )

        return items

    def get_diff(self, base_branch: str, head_branch: str) -> str:
        """Lấy Git diff giữa hai nhánh mà không checkout."""
        res = self._run_git(["diff", f"{base_branch}...{head_branch}"])
        return res.stdout

    def get_diff_files(self, base_branch: str, head_branch: str) -> list[str]:
        """Lấy danh sách các file thay đổi giữa hai nhánh."""
        res = self._run_git(["diff", "--name-only", f"{base_branch}...{head_branch}"])
        return [f.strip() for f in res.stdout.splitlines() if f.strip()]

    def get_commit_diff(self, commit_sha: str) -> str:
        """Lấy Git diff của một commit (hoặc merge commit)."""
        res = self._run_git(["show", "--format=", "--patch", commit_sha], check=False)
        return res.stdout if res.returncode == 0 else ""

    def get_commit_diff_files(self, commit_sha: str) -> list[str]:
        """Lấy danh sách các file thay đổi trong một commit."""
        res = self._run_git(["show", "--format=", "--name-only", commit_sha], check=False)
        if res.returncode != 0:
            return []
        return [f.strip() for f in res.stdout.splitlines() if f.strip()]

    def get_log(self, branch: str = "main", limit: int = 10) -> list[GitCommitInfo]:
        """Lấy lịch sử commit của nhánh mà không checkout."""
        res = self._run_git(
            ["log", f"-n{limit}", "--format=%H|%s|%an|%cI", branch],
            check=False,
        )
        if res.returncode != 0:
            return []

        commits: list[GitCommitInfo] = []
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split("|", 3)
            if len(parts) >= 4:
                sha, msg, author, date_str = parts[0], parts[1], parts[2], parts[3]
                try:
                    dt = datetime.fromisoformat(date_str)
                except Exception:
                    dt = datetime.now()
                commits.append(
                    GitCommitInfo(
                        sha=sha,
                        message=msg,
                        author=author,
                        date=dt,
                    )
                )
        return commits

    def get_file_history(
        self, rel_path: str, branch: str = "main", limit: int = 20
    ) -> list[GitCommitInfo]:
        """Lấy lịch sử commit của riêng một file mà không checkout."""
        clean_path = rel_path.replace("\\", "/").lstrip("/")
        res = self._run_git(
            ["log", f"-n{limit}", "--format=%H|%s|%an|%cI", branch, "--", clean_path],
            check=False,
        )
        if res.returncode != 0:
            return []

        commits: list[GitCommitInfo] = []
        for line in res.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split("|", 3)
            if len(parts) >= 4:
                sha, msg, author, date_str = parts[0], parts[1], parts[2], parts[3]
                try:
                    dt = datetime.fromisoformat(date_str)
                except Exception:
                    dt = datetime.now()
                commits.append(
                    GitCommitInfo(
                        sha=sha,
                        message=msg,
                        author=author,
                        date=dt,
                    )
                )
        return commits


    # =========================================================================
    # QUẢN LÝ NHÁNH (BRANCH MANAGEMENT)
    # =========================================================================

    def create_branch(self, branch_name: str, base_branch: str = "main"):
        """Tạo nhánh mới từ base_branch."""
        if self.branch_exists(branch_name):
            raise BranchExistsError(f"Nhánh '{branch_name}' đã tồn tại.")

        if not self.branch_exists(base_branch):
            raise BranchNotFoundError(f"Nhánh gốc '{base_branch}' không tồn tại.")

        with self._lock:
            self._run_git(["branch", branch_name, base_branch])
            logger.info(f"Đã tạo nhánh '{branch_name}' từ '{base_branch}'")

    def delete_branch(self, branch_name: str, force: bool = False):
        """Xóa nhánh. Cấm xóa main/master."""
        if branch_name in self.PROTECTED_BRANCHES:
            raise ProtectedBranchError(f"Cấm xóa nhánh được bảo vệ: '{branch_name}'.")

        if not self.branch_exists(branch_name):
            raise BranchNotFoundError(f"Nhánh '{branch_name}' không tồn tại.")

        with self._lock:
            flag = "-D" if force else "-d"
            self._run_git(["branch", flag, branch_name])
            logger.info(f"Đã xóa nhánh '{branch_name}'")

    # =========================================================================
    # GHI FILE VÀ COMMIT CÔ LẬP (TEMPORARY DIRECTORY + GIT WORKTREE)
    # =========================================================================

    def commit_files_with_worktree(
        self,
        branch: str,
        files: list[FileChangeItem],
        message: str,
        author_name: str = "Developer",
        author_email: str = "dev@rpa.local",
    ) -> str:
        """
        Ghi file và commit cô lập tuyệt đối:
        1. Tạo thư mục tạm `TemporaryDirectory()`.
        2. Gắn `git worktree add <temp_dir> <branch>`.
        3. Ghi/sửa/xóa file trong temp_dir.
        4. Commit trong temp_dir.
        5. Xóa worktree và dọn dẹp.
        -> Working directory chính của server không bao giờ bị đụng tới!
        """
        if branch in self.PROTECTED_BRANCHES:
            raise ProtectedBranchError(
                f"Cấm commit trực tiếp lên nhánh được bảo vệ: '{branch}'."
            )

        with self._lock:
            # Nếu branch chưa tồn tại, tạo từ main
            if not self.branch_exists(branch):
                self._run_git(["branch", branch, "main"])

            with tempfile.TemporaryDirectory() as temp_dir:
                worktree_path = Path(temp_dir)
                try:
                    # Gắn worktree vào thư mục tạm
                    self._run_git(["worktree", "add", str(worktree_path), branch])

                    # Thực hiện ghi / xóa file trong worktree
                    for file_item in files:
                        clean_rel_path = file_item.path.replace("\\", "/").lstrip("/")
                        target_file = worktree_path / clean_rel_path

                        if file_item.change_type == FileChangeType.DELETE:
                            if target_file.exists():
                                target_file.unlink()
                        else:
                            target_file.parent.mkdir(parents=True, exist_ok=True)
                            raw_content = file_item.content

                            # Serialize nếu content là dict
                            if isinstance(raw_content, dict):
                                if target_file.suffix in [".yaml", ".yml"]:
                                    content_str = yaml.dump(
                                        raw_content,
                                        allow_unicode=True,
                                        sort_keys=False,
                                    )
                                else:
                                    content_str = json.dumps(
                                        raw_content,
                                        indent=2,
                                        ensure_ascii=False,
                                    )
                            elif raw_content is None:
                                content_str = ""
                            else:
                                content_str = str(raw_content)

                            # Chuẩn hóa toàn bộ line endings thành LF (\n), loại bỏ hoàn toàn hiện tượng \r\r\n trên Windows
                            normalized_content = content_str.replace("\r\n", "\n").replace("\r", "\n")
                            target_file.write_bytes(normalized_content.encode("utf-8"))

                    # Thực hiện add và commit trong worktree
                    self._run_git(["add", "-A"], cwd=worktree_path)
                    self._run_git(
                        [
                            "-c", f"user.name={author_name}",
                            "-c", f"user.email={author_email}",
                            "commit", "-m", message, "--allow-empty",
                        ],
                        cwd=worktree_path,
                    )

                    # Lấy Commit SHA mới nhất
                    sha_res = self._run_git(["rev-parse", "HEAD"], cwd=worktree_path)
                    commit_sha = sha_res.stdout.strip()
                    logger.info(f"Đã commit cô lập thành công vào nhánh '{branch}', SHA: {commit_sha}")
                    return commit_sha

                finally:
                    # Dọn dẹp worktree an toàn
                    self._run_git(
                        ["worktree", "remove", "--force", str(worktree_path)],
                        check=False,
                    )
                    self._run_git(["worktree", "prune"], check=False)

    # =========================================================================
    # MERGE VÀO MAIN KHI DUYỆT PULL REQUEST
    # =========================================================================

    def merge_branch_to_main(
        self,
        source_branch: str,
        reviewer_name: str = "Lead Reviewer",
        reviewer_email: str = "reviewer@rpa.local",
    ) -> str:
        """
        Merge nhánh source_branch vào main sau khi Pull Request được Approve.
        Đảm bảo an toàn thread-safe và xử lý xung đột nếu có.
        """
        if not self.branch_exists(source_branch):
            raise BranchNotFoundError(f"Nhánh '{source_branch}' không tồn tại.")

        with self._lock:
            # 1. Chuyển working tree của repo về main (nếu chưa ở main)
            current_branch = self.get_current_branch()
            if current_branch != "main":
                self._run_git(["checkout", "main"])

            # 2. Thực hiện Merge
            merge_msg = f"Merge branch '{source_branch}' into main [Approved by {reviewer_name}]"
            res = self._run_git(
                [
                    "-c", f"user.name={reviewer_name}",
                    "-c", f"user.email={reviewer_email}",
                    "merge", "--no-ff", "-m", merge_msg, source_branch,
                ],
                check=False,
            )

            if res.returncode != 0:
                # Nếu xảy ra Merge Conflict, hủy bỏ merge ngay lập tức
                self._run_git(["merge", "--abort"], check=False)
                raise PRMergeConflictError(
                    f"Xung đột Merge Conflict giữa '{source_branch}' và 'main':\n{res.stderr.strip() or res.stdout.strip()}"
                )

            # 3. Lấy SHA của commit merge
            sha_res = self._run_git(["rev-parse", "HEAD"])
            merge_sha = sha_res.stdout.strip()
            logger.info(f" Đã merge thành công nhánh '{source_branch}' vào 'main', SHA: {merge_sha}")
            return merge_sha

    # =========================================================================
    # CÁC THAO TÁC VỚI REMOTE GIT SERVER (DISTRIBUTED GITOPS)
    # =========================================================================

    def has_remote(self, remote_name: str = "origin") -> bool:
        """Kiểm tra repository có remote tương ứng hay không."""
        res = self._run_git(["remote"], check=False)
        remotes = [r.strip() for r in res.stdout.splitlines() if r.strip()]
        return remote_name in remotes

    def fetch(self, remote_name: str = "origin", branch: str | None = None) -> bool:
        """Thực hiện fetch từ remote server."""
        if not self.has_remote(remote_name):
            return False

        args = ["fetch", remote_name]
        if branch:
            args.append(branch)

        res = self._run_git(args, check=False)
        if res.returncode != 0:
            raise GitExecutionError(f"Fetch từ remote '{remote_name}' thất bại: {res.stderr.strip()}")
        return True

    def sync_hard_reset_main(
        self, remote_name: str = "origin", branch: str = "main"
    ) -> str:
        """
        Đồng bộ sạch sẽ bản mới nhất từ remote branch main:
        1. Fetch remote origin main
        2. Checkout main
        3. Reset --hard origin/main
        4. Clean untracked files
        Trả về Commit SHA mới nhất.
        """
        with self._lock:
            # 1. Fetch từ remote
            self.fetch(remote_name=remote_name, branch=branch)

            # 2. Đảm bảo đang ở nhánh target (main)
            current_branch = self.get_current_branch()
            if current_branch != branch:
                self._run_git(["checkout", branch])

            # 3. Reset --hard về origin/main để loại bỏ hoàn toàn dirty state/conflict
            self._run_git(["reset", "--hard", f"{remote_name}/{branch}"])

            # 4. Dọn dẹp các file untracked phát sinh
            self._run_git(["clean", "-fd"], check=False)

            # 5. Lấy commit SHA mới nhất
            sha_res = self._run_git(["rev-parse", "HEAD"])
            latest_sha = sha_res.stdout.strip()
            logger.info(f" Đồng bộ GitOps từ '{remote_name}/{branch}' thành công! HEAD: {latest_sha}")
            return latest_sha

    def push(
        self,
        remote_name: str = "origin",
        branch: str = "main",
        set_upstream: bool = False,
    ) -> bool:
        """Đẩy các commit của branch lên remote server."""
        if not self.has_remote(remote_name):
            logger.info(f"Repo không có remote '{remote_name}', bỏ qua push.")
            return False

        with self._lock:
            cmd = ["push"]
            if set_upstream:
                cmd.extend(["-u", remote_name, branch])
            else:
                cmd.extend([remote_name, branch])

            res = self._run_git(cmd, check=False)
            if res.returncode != 0:
                raise GitExecutionError(f"Push lên remote '{remote_name}/{branch}' thất bại: {res.stderr.strip()}")

            logger.info(f" Đã push thành công '{branch}' lên remote '{remote_name}'")
            return True

