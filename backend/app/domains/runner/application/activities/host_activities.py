# backend/app/domains/runner/application/activities/host_activities.py
from __future__ import annotations

import asyncio
from typing import Any

from temporalio import activity
from temporalio.exceptions import ApplicationError

from backend.app.core import config


class HostActivities:
    """Activity điều phối và định danh Host Runner trong kiến trúc Worker-Specific Task Queues.

    Cung cấp cơ chế Exclusive Host Lease (Khóa độc quyền máy Worker):
    - Đảm bảo mỗi máy tính vật lý chỉ thực thi duy nhất 1 Workflow tại một thời điểm.
    - Các Workflow tiếp theo sẽ tự động xếp hàng chờ (Queue) với cơ chế Heartbeat,
      tránh xung đột giao diện UI/Desktop/Browser (chuột, phím, focus, port 9222).
    """

    def __init__(
        self,
        host_id: str | None = None,
        host_task_queue: str | None = None,
    ) -> None:
        self.host_id = host_id or config.RPA_MACHINE_ID
        self.host_task_queue = host_task_queue or config.HOST_TASK_QUEUE
        self._active_workflow_id: str | None = None
        self._lock = asyncio.Lock()
        self._available_event = asyncio.Event()
        self._available_event.set()

    @activity.defn(name="acquire_host_activity")
    async def acquire_host_activity(
        self,
        workflow_id_or_exclude: str | list[str] | None = None,
        exclude_hosts: list[str] | None = None,
    ) -> dict[str, str]:
        """Bắt tay và cấp quyền độc quyền (Exclusive Lease) cho Workflow trên máy này.

        Nếu host_id của Worker này nằm trong exclude_hosts (do máy vừa bị failover),
        sẽ ném exception để Temporal Server dispatch sang Worker khác.

        Nếu máy đang bận chạy một Workflow khác, Activity sẽ duy trì heartbeat định kỳ
        và xếp hàng chờ cho đến khi máy được giải phóng.
        """
        # Hỗ trợ tương thích ngược cả 2 kiểu truyền tham số:
        # 1. args=[exclude_hosts] (cũ)
        # 2. args=[workflow_id, exclude_hosts] (mới)
        if isinstance(workflow_id_or_exclude, list):
            actual_exclude_hosts = workflow_id_or_exclude
            workflow_id = None
        else:
            workflow_id = workflow_id_or_exclude
            actual_exclude_hosts = exclude_hosts

        target_wf_id = workflow_id or "anonymous_run"

        if actual_exclude_hosts and self.host_id in actual_exclude_hosts:
            activity.logger.warning(
                f"⚠️ Host '{self.host_id}' nằm trong exclude_hosts {actual_exclude_hosts}. Từ chối nhận job."
            )
            raise ApplicationError(
                f"Host '{self.host_id}' nằm trong danh sách loại trừ.",
                type="HOST_EXCLUDED",
                non_retryable=False,
            )

        # Chờ nhận slot độc quyền trên Host
        while True:
            async with self._lock:
                if (
                    self._active_workflow_id is None
                    or self._active_workflow_id == target_wf_id
                ):
                    self._active_workflow_id = target_wf_id
                    self._available_event.clear()
                    activity.logger.info(
                        f"🔒 Host '{self.host_id}' (queue: '{self.host_task_queue}') đã cấp quyền ĐỘC QUYỀN cho Workflow '{target_wf_id}'!"
                    )
                    return {
                        "host_id": self.host_id,
                        "host_task_queue": self.host_task_queue,
                    }

            # Đang có Workflow khác chiếm máy -> Báo nhịp tim về Temporal Server và chờ đợi
            if activity.in_activity():
                activity.heartbeat(
                    f"Host '{self.host_id}' đang bận xử lý Workflow '{self._active_workflow_id}'. Workflow '{target_wf_id}' đang xếp hàng chờ..."
                )
            activity.logger.info(
                f"⏳ Host '{self.host_id}' đang bận bởi Workflow '{self._active_workflow_id}'. Workflow '{target_wf_id}' đang xếp hàng trong Queue..."
            )
            try:
                await asyncio.wait_for(self._available_event.wait(), timeout=3.0)
            except asyncio.TimeoutError:
                pass

    @activity.defn(name="release_host_activity")
    async def release_host_activity(self, workflow_id: str | None = None) -> bool:
        """Giải phóng quyền sở hữu máy để các Workflow tiếp theo trong hàng đợi được vào thực thi."""
        target_wf_id = workflow_id or "anonymous_run"
        async with self._lock:
            if (
                self._active_workflow_id is None
                or self._active_workflow_id == target_wf_id
                or workflow_id is None
            ):
                released_id = self._active_workflow_id
                self._active_workflow_id = None
                self._available_event.set()
                activity.logger.info(
                    f"🔓 Host '{self.host_id}' đã giải phóng thành công từ Workflow '{released_id}'. Sẵn sàng phục vụ kịch bản tiếp theo!"
                )
                return True
            else:
                activity.logger.warning(
                    f"⚠️ Yêu cầu giải phóng từ workflow '{target_wf_id}' nhưng máy đang được giữ bởi '{self._active_workflow_id}'."
                )
                return False
