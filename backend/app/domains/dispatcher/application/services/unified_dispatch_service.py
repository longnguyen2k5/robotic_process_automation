from __future__ import annotations

import datetime
import logging
import uuid
from typing import TYPE_CHECKING, Any

from backend.app.domains.compiler.domain.schemas.blueprint import BlueprintOptions
from backend.app.domains.dispatcher.application.dtos.dispatch_dtos import (
    DispatchPlanCommand,
)
from backend.app.domains.dispatcher.application.dtos.unified_dispatch_dtos import (
    DispatchItemResultDTO,
    UnifiedDispatchCommand,
    UnifiedDispatchResultDTO,
)
from backend.app.domains.dispatcher.domain.exceptions import InvalidPlanInputError

if TYPE_CHECKING:
    from backend.app.domains.changes.domain.interfaces.change_repository_interface import (
        IChangeRepository,
    )
    from backend.app.domains.compiler.application.blueprint_registry_service import (
        BlueprintRegistryService,
    )
    from backend.app.domains.dispatcher.application.services.plan_dispatcher_service import (
        PlanDispatcherService,
    )

logger = logging.getLogger(__name__)


class UnifiedDispatchService:
    """
    Application Service hợp nhất điều phối mọi hành vi kích hoạt thực thi:
    - Kích hoạt theo Change đơn lẻ (hỗ trợ cờ dry_run).
    - Kích hoạt hàng loạt nhiều Change (Batch Dispatch - Live Run).
    - Kích hoạt trực tiếp Blueprint ad-hoc (hỗ trợ cờ dry_run).
    """

    def __init__(
        self,
        dispatcher: PlanDispatcherService,
        change_repo: IChangeRepository,
        registry: BlueprintRegistryService | None = None,
    ) -> None:
        self.dispatcher = dispatcher
        self.change_repo = change_repo
        self.registry = registry

    async def dispatch(self, cmd: UnifiedDispatchCommand) -> UnifiedDispatchResultDTO:
        # Trường hợp 1: Chạy theo Change ID (đơn lẻ hoặc hàng loạt)
        if cmd.change_ids:
            return await self._dispatch_changes(cmd)

        # Trường hợp 2: Chạy trực tiếp Blueprint ad-hoc
        if cmd.blueprint_id and cmd.blueprint_id.strip():
            return await self._dispatch_adhoc(cmd)

        raise InvalidPlanInputError(
            "Cần cung cấp ít nhất một 'change_ids' hoặc 'blueprint_id' để kích hoạt kịch bản."
        )

    async def _dispatch_changes(self, cmd: UnifiedDispatchCommand) -> UnifiedDispatchResultDTO:
        changes = self.change_repo.get_by_ids(cmd.change_ids)
        changes_by_id = {c.id: c for c in changes}

        is_batch = len(cmd.change_ids) > 1
        batch_id = f"batch-{uuid.uuid4().hex[:10]}" if is_batch else None
        now_str = datetime.datetime.now().strftime("%H:%M:%S")

        items: list[DispatchItemResultDTO] = []
        successful_count = 0
        failed_count = 0

        for cid in cmd.change_ids:
            change = changes_by_id.get(cid)
            if not change:
                failed_count += 1
                items.append(
                    DispatchItemResultDTO(
                        change_id=cid,
                        change_name="Unknown",
                        blueprint_id="Unknown",
                        status="FAILED",
                        error_message=f"Không tìm thấy kịch bản Change với ID '{cid}'.",
                    )
                )
                continue

            # Dry-run chỉ áp dụng cho chạy đơn lẻ
            effective_dry_run = cmd.dry_run if not is_batch else False

            try:
                # Kiểm tra missing inputs nếu có registry
                if self.registry:
                    try:
                        blueprint = self.registry.get_parsed_blueprint(change.blueprint_id)
                        if blueprint and blueprint.inputs:
                            inputs = change.inputs or {}
                            missing_fields = [
                                k
                                for k in blueprint.inputs
                                if k not in inputs
                                or inputs[k] is None
                                or str(inputs[k]).strip() == ""
                            ]
                            if missing_fields:
                                raise InvalidPlanInputError(
                                    f"Blueprint yêu cầu các trường bắt buộc chưa điền: [{', '.join(missing_fields)}]."
                                )
                    except InvalidPlanInputError:
                        raise
                    except Exception as b_err:
                        logger.warning(
                            f"Không thể kiểm tra schema blueprint '{change.blueprint_id}': {b_err}"
                        )

                # Xây dựng options_override
                options_dict = dict(change.options_override or {})
                if effective_dry_run:
                    options_dict["dry_run"] = True
                options = BlueprintOptions(**options_dict) if options_dict else None

                # Đặt tên phiên chạy
                suffix = " (Dry Run)" if effective_dry_run else ""
                run_name = f"{change.name}{suffix} - {now_str}"

                command = DispatchPlanCommand(
                    blueprint_id=change.blueprint_id,
                    run_name=run_name,
                    inputs=change.inputs or {},
                    options_override=options,
                    triggered_by=cmd.triggered_by,
                    task_queue=cmd.task_queue,
                    change_id=change.id,
                    batch_id=batch_id,
                )

                dispatch_res = await self.dispatcher.dispatch_plan(command)
                successful_count += 1
                items.append(
                    DispatchItemResultDTO(
                        change_id=change.id,
                        change_name=change.name,
                        blueprint_id=change.blueprint_id,
                        workflow_id=dispatch_res.workflow_id,
                        run_name=dispatch_res.run_name,
                        status=dispatch_res.status,
                        dry_run=effective_dry_run,
                        dispatched_at=dispatch_res.dispatched_at,
                        message=dispatch_res.message,
                    )
                )

            except Exception as err:
                failed_count += 1
                logger.exception(f"Lỗi khi kích hoạt Change '{cid}': {err}")
                items.append(
                    DispatchItemResultDTO(
                        change_id=change.id,
                        change_name=change.name,
                        blueprint_id=change.blueprint_id,
                        status="FAILED",
                        dry_run=effective_dry_run,
                        error_message=str(err),
                    )
                )

        return UnifiedDispatchResultDTO(
            total=len(cmd.change_ids),
            successful_count=successful_count,
            failed_count=failed_count,
            batch_id=batch_id,
            items=items,
        )

    async def _dispatch_adhoc(self, cmd: UnifiedDispatchCommand) -> UnifiedDispatchResultDTO:
        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        effective_dry_run = cmd.dry_run
        suffix = " (Dry Run)" if effective_dry_run else ""
        run_name = cmd.run_name or f"{cmd.blueprint_id}{suffix} - {now_str}"

        options_dict = dict(cmd.options_override or {})
        if effective_dry_run:
            options_dict["dry_run"] = True
        options = BlueprintOptions(**options_dict) if options_dict else None

        command = DispatchPlanCommand(
            blueprint_id=cmd.blueprint_id,  # type: ignore
            run_name=run_name,
            inputs=cmd.inputs,
            options_override=options,
            triggered_by=cmd.triggered_by,
            task_queue=cmd.task_queue,
        )

        dispatch_res = await self.dispatcher.dispatch_plan(command)
        item = DispatchItemResultDTO(
            blueprint_id=cmd.blueprint_id,  # type: ignore
            workflow_id=dispatch_res.workflow_id,
            run_name=dispatch_res.run_name,
            status=dispatch_res.status,
            dry_run=effective_dry_run,
            dispatched_at=dispatch_res.dispatched_at,
            message=dispatch_res.message,
        )

        return UnifiedDispatchResultDTO(
            total=1,
            successful_count=1,
            failed_count=0,
            batch_id=None,
            items=[item],
        )
