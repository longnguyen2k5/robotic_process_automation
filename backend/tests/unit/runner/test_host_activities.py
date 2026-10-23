import pytest
from temporalio.exceptions import ApplicationError

from backend.app.domains.runner.application.activities.host_activities import (
    HostActivities,
)


@pytest.mark.asyncio
async def test_acquire_host_activity_success():
    activities = HostActivities(
        host_id="machine_01",
        host_task_queue="rpa-host-machine_01",
    )
    result = await activities.acquire_host_activity(exclude_hosts=["machine_02"])
    assert result == {
        "host_id": "machine_01",
        "host_task_queue": "rpa-host-machine_01",
    }


@pytest.mark.asyncio
async def test_acquire_host_activity_excluded_raises():
    activities = HostActivities(
        host_id="machine_01",
        host_task_queue="rpa-host-machine_01",
    )
    with pytest.raises(ApplicationError) as exc_info:
        await activities.acquire_host_activity(exclude_hosts=["machine_01", "machine_02"])

    assert exc_info.value.type == "HOST_EXCLUDED"
    assert "machine_01" in str(exc_info.value)


@pytest.mark.asyncio
async def test_acquire_and_release_host_exclusive_lock():
    activities = HostActivities(
        host_id="machine_01",
        host_task_queue="rpa-host-machine_01",
    )
    # 1. wf1 acquires lock
    res1 = await activities.acquire_host_activity(workflow_id_or_exclude="wf_01")
    assert res1["host_id"] == "machine_01"
    assert activities._active_workflow_id == "wf_01"

    # 2. wf1 re-acquires (idempotent for same workflow_id)
    res1_re = await activities.acquire_host_activity(workflow_id_or_exclude="wf_01")
    assert res1_re["host_id"] == "machine_01"

    # 3. wf1 releases lock
    released = await activities.release_host_activity("wf_01")
    assert released is True
    assert activities._active_workflow_id is None

    # 4. wf2 can now acquire
    res2 = await activities.acquire_host_activity(workflow_id_or_exclude="wf_02")
    assert res2["host_id"] == "machine_01"
    assert activities._active_workflow_id == "wf_02"


@pytest.mark.asyncio
async def test_exclusive_host_sequential_queue():
    import asyncio

    activities = HostActivities(
        host_id="machine_01",
        host_task_queue="rpa-host-machine_01",
    )
    execution_order = []

    async def workflow_job(wf_id: str, work_delay: float):
        await activities.acquire_host_activity(workflow_id_or_exclude=wf_id)
        execution_order.append(f"{wf_id}_start")
        await asyncio.sleep(work_delay)
        execution_order.append(f"{wf_id}_end")
        await activities.release_host_activity(wf_id)

    # Launch wf1, wf2, wf3 simultaneously
    await asyncio.gather(
        workflow_job("wf_A", 0.05),
        workflow_job("wf_B", 0.05),
        workflow_job("wf_C", 0.05),
    )

    # Verify sequential execution without overlapping
    assert execution_order == [
        "wf_A_start", "wf_A_end",
        "wf_B_start", "wf_B_end",
        "wf_C_start", "wf_C_end",
    ]

