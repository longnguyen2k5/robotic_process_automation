from temporalio import activity

from backend.app.domains.gitops.application.sync_service import GitSyncService


class GitSyncActivities:
    def __init__(self, sync_service: GitSyncService):
        self.sync_service = sync_service

    @activity.defn(name="sync_gitops_repo_activity")
    async def sync_gitops_repo_activity(self) -> dict:
        """
        Kéo và đồng bộ mã nguồn kịch bản RPA từ Remote Git Server về local disk của Worker.
        Activity này được Workflow thực thi đầu tiên trước khi Compile Blueprint.
        """
        activity.logger.info("🔄 [Activity] Bắt đầu đồng bộ GitOps repository từ Remote...")
        result = self.sync_service.sync_from_remote()
        activity.logger.info(
            f"✅ [Activity] Đồng bộ GitOps hoàn tất: branch='{result.branch}', "
            f"SHA='{result.commit_sha}' ({result.duration_ms:.0f}ms) - {result.message}"
        )
        return result.model_dump()
