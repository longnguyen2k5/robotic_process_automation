class GitOpsError(Exception):
    """Lỗi cơ sở cho toàn bộ domain GitOps."""
    pass


class ProtectedBranchError(GitOpsError):
    """Ném ra khi người dùng cố tình ghi hoặc xóa nhánh được bảo vệ (như 'main')."""
    pass


class BranchExistsError(GitOpsError):
    """Ném ra khi tạo nhánh đã tồn tại trong repository."""
    pass


class BranchNotFoundError(GitOpsError):
    """Ném ra khi thao tác với một nhánh không tồn tại."""
    pass


class InvalidBranchNameError(GitOpsError):
    """Ném ra khi tên nhánh không hợp lệ theo quy chuẩn Git."""
    pass


class PRNotFoundError(GitOpsError):
    """Ném ra khi không tìm thấy Pull Request theo ID."""
    pass


class PRAlreadyReviewedError(GitOpsError):
    """Ném ra khi thao tác review một Pull Request đã được duyệt hoặc đóng."""
    pass


class PRMergeConflictError(GitOpsError):
    """Ném ra khi xảy ra xung đột (Merge Conflict) trong quá trình merge vào main."""
    pass


class PRInvalidStateError(GitOpsError):
    """Ném ra khi trạng thái PR không hợp lệ cho hành động yêu cầu."""
    pass


class GitFileNotFoundError(GitOpsError):
    """Ném ra khi file không tồn tại trên nhánh hoặc commit chỉ định."""
    pass


class GitExecutionError(GitOpsError):
    """Ném ra khi lệnh Git thất bại."""
    pass


class SchemaValidationError(GitOpsError):
    """Ném ra khi nội dung file gửi lên không hợp lệ theo Schema."""
    pass


class GitOpsPermissionError(GitOpsError):
    """Ném ra khi người dùng không đủ quyền RBAC để thực hiện thao tác."""
    pass


class GitSyncError(GitOpsError):
    """Ném ra khi quá trình đồng bộ Git từ Remote Server thất bại."""
    pass


class GitRemoteError(GitOpsError):
    """Ném ra khi có lỗi kết nối hoặc thao tác với Git Remote Server."""
    pass

