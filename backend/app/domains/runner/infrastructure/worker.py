import asyncio
import logging
import os
import signal
import sys
from pathlib import Path

from backend.app.core import config
from backend.app.domains.compiler.application.blueprint_registry_service import (
    BlueprintRegistryService,
)
from backend.app.domains.compiler.infrastructure.gitops_loader import GitOpsLoader
from backend.app.domains.gitops.application.sync_service import GitSyncService
from backend.app.domains.gitops.infrastructure.git_client import GitClient
from backend.app.domains.runner.application.activities.action_activities import (
    ActionActivities,
)
from backend.app.domains.runner.application.activities.compiler_activities import (
    CompilerActivities,
)
from backend.app.domains.runner.application.activities.execution_history_activities import (
    ExecutionHistoryActivities,
)
from backend.app.domains.runner.application.activities.git_sync_activities import (
    GitSyncActivities,
)
from backend.app.domains.runner.application.activities.host_activities import (
    HostActivities,
)
from backend.app.domains.runner.application.workflows.blueprint_runner_workflow import (
    BlueprintRunnerWorkflow,
)
from backend.app.domains.runner.infrastructure.client import get_temporal_client
from backend.app.infrastructure.storage.local_storage import LocalStorageService
from temporalio.worker import Worker
from temporalio.worker.workflow_sandbox import (
    SandboxedWorkflowRunner,
    SandboxRestrictions,
)

# Thiết lập logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s]: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("temporal-worker")


async def create_worker(
    temporal_host: str = config.TEMPORAL_HOST,
    namespace: str = config.TEMPORAL_NAMESPACE,
    task_queue: str = config.DEFAULT_TASK_QUEUE,
    gitops_dir: Path = config.GITOPS_DIR,
    storage_dir: Path = config.AUDIT_MEDIAS_DIR,
) -> Worker:
    """Khởi tạo một Worker đơn lẻ (tương thích ngược cho test và standalone run)."""
    client = await get_temporal_client()

    # 1. Khởi tạo Storage & Registry dependencies
    storage_service = LocalStorageService(base_dir=str(storage_dir))
    gitops_loader = GitOpsLoader(gitops_repo_path=str(gitops_dir))
    blueprint_registry = BlueprintRegistryService(gitops_loader=gitops_loader)
    git_client = GitClient(repo_path=str(gitops_dir))
    git_sync_service = GitSyncService(git_client=git_client)

    # 2. Khởi tạo Activity instances
    git_sync_activities = GitSyncActivities(sync_service=git_sync_service)
    compiler_activities = CompilerActivities(registry_service=blueprint_registry)
    action_activities = ActionActivities(storage_service=storage_service)
    host_activities = HostActivities(
        host_id=config.RPA_MACHINE_ID,
        host_task_queue=config.HOST_TASK_QUEUE,
    )
    exec_history_activities = ExecutionHistoryActivities()

    # 3. Đăng ký Workflows và Activities vào Worker
    workflow_runner = SandboxedWorkflowRunner(
        restrictions=SandboxRestrictions.default.with_passthrough_modules("jinja2")
    )

    worker = Worker(
        client,
        task_queue=task_queue,
        workflows=[BlueprintRunnerWorkflow],
        activities=[
            git_sync_activities.sync_gitops_repo_activity,
            compiler_activities.compile_blueprint_activity,
            action_activities.execute_action_activity,
            action_activities.cleanup_session_activity,
            host_activities.acquire_host_activity,
            host_activities.release_host_activity,
            exec_history_activities.record_workflow_start_activity,
            exec_history_activities.record_workflow_finish_activity,
        ],
        max_concurrent_activities=1,
        workflow_runner=workflow_runner,
    )
    logger.info(
        f" Đã đăng ký Workflow và Activities trên Task Queue: '{task_queue}' (max_concurrent_activities=1)"
    )
    return worker


async def create_dual_workers(
    global_task_queue: str = config.DEFAULT_TASK_QUEUE,
    host_task_queue: str = config.HOST_TASK_QUEUE,
    gitops_dir: Path = config.GITOPS_DIR,
    storage_dir: Path = config.AUDIT_MEDIAS_DIR,
) -> list[Worker]:
    """Khởi tạo cặp Dual-Worker theo chuẩn Temporal Worker-Specific Task Queues:
    - Global Worker: lắng nghe queue chung để nhận Workflow và điều phối acquire host.
    - Host Worker: lắng nghe queue riêng của máy để chạy các UI Action vật lý trên máy này.
    """
    client = await get_temporal_client()

    storage_service = LocalStorageService(base_dir=str(storage_dir))
    gitops_loader = GitOpsLoader(gitops_repo_path=str(gitops_dir))
    blueprint_registry = BlueprintRegistryService(gitops_loader=gitops_loader)
    git_client = GitClient(repo_path=str(gitops_dir))
    git_sync_service = GitSyncService(git_client=git_client)

    git_sync_activities = GitSyncActivities(sync_service=git_sync_service)
    compiler_activities = CompilerActivities(registry_service=blueprint_registry)
    action_activities = ActionActivities(storage_service=storage_service)
    host_activities = HostActivities(
        host_id=config.RPA_MACHINE_ID,
        host_task_queue=host_task_queue,
    )
    exec_history_activities = ExecutionHistoryActivities()

    workflow_runner = SandboxedWorkflowRunner(
        restrictions=SandboxRestrictions.default.with_passthrough_modules("jinja2")
    )

    # 1. Global Worker: điều phối chung
    global_worker = Worker(
        client,
        task_queue=global_task_queue,
        workflows=[BlueprintRunnerWorkflow],
        activities=[
            git_sync_activities.sync_gitops_repo_activity,
            compiler_activities.compile_blueprint_activity,
            host_activities.acquire_host_activity,
            host_activities.release_host_activity,
            exec_history_activities.record_workflow_start_activity,
            exec_history_activities.record_workflow_finish_activity,
        ],
        workflow_runner=workflow_runner,
    )

    # 2. Host Worker: chuyên trách action vật lý trên máy này (ĐỘC QUYỀN 1 ACTIVITY TẠI 1 THỜI ĐIỂM)
    host_worker = Worker(
        client,
        task_queue=host_task_queue,
        workflows=[],  # Workflow chỉ cần đăng ký ở Global
        activities=[
            action_activities.execute_action_activity,
            action_activities.cleanup_session_activity,
            host_activities.acquire_host_activity,
            host_activities.release_host_activity,
        ],
        max_concurrent_activities=1,
        workflow_runner=workflow_runner,
    )

    logger.info(
        f" Đã khởi tạo Dual-Worker: Global Queue='{global_task_queue}', Host Queue='{host_task_queue}' (Host Concurrency=1, Machine ID='{config.RPA_MACHINE_ID}')"
    )
    return [global_worker, host_worker]


async def run_worker():
    """Hàm chạy Worker chính với cơ chế Dual-Queue và graceful shutdown."""
    global_queue = os.getenv("TEMPORAL_TASK_QUEUE", config.DEFAULT_TASK_QUEUE)
    host_queue = os.getenv("TEMPORAL_HOST_TASK_QUEUE", config.HOST_TASK_QUEUE)

    # Nếu global_queue khác host_queue -> chạy Dual-Worker
    if global_queue != host_queue:
        workers = await create_dual_workers(
            global_task_queue=global_queue,
            host_task_queue=host_queue,
        )
    else:
        single_worker = await create_worker(task_queue=global_queue)
        workers = [single_worker]

    stop_event = asyncio.Event()

    def _signal_handler():
        logger.info("Nhận tín hiệu dừng, đang tắt worker...")
        stop_event.set()

    loop = asyncio.get_running_loop()
    if sys.platform != "win32":
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, _signal_handler)

    logger.info("🚀 Đang khởi chạy các Workers...")
    try:
        tasks = [asyncio.create_task(w.run()) for w in workers]
        if sys.platform == "win32":
            await asyncio.gather(*tasks)
        else:
            await stop_event.wait()
            for t in tasks:
                t.cancel()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Dừng worker theo yêu cầu người dùng.")
    finally:
        logger.info("🛑 Toàn bộ Temporal Workers đã dừng hoàn toàn.")


def main():
    """Entry point khi chạy trực tiếp file."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        logger.info("Đã nhận ngắt từ bàn phím (Ctrl+C). Thoát chương trình.")


if __name__ == "__main__":
    main()
