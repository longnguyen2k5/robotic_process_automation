from __future__ import annotations

import datetime
import logging
from typing import Any
import uuid

from backend.app.domains.changes.application.dtos.change_dtos import (
    BatchDispatchResultDTO,
    BatchDispatchResultItemDTO,
    ChangeDetailDTO,
    ChangeFilterDTO,
    ChangeLastRunDTO,
    CreateChangeDTO,
    UpdateChangeDTO,
)
from backend.app.domains.changes.domain.exceptions import (
    ChangeNotFoundError,
    InvalidChangeDataError,
)
from backend.app.domains.changes.domain.interfaces.change_repository_interface import (
    IChangeRepository,
)
from backend.app.domains.compiler.domain.schemas.blueprint import BlueprintOptions
from backend.app.domains.dispatcher.application.dtos.dispatch_dtos import (
    DispatchPlanCommand,
)
from backend.app.domains.dispatcher.application.services.plan_dispatcher_service import (
    PlanDispatcherService,
)
from backend.app.infrastructure.database.models import ChangeModel, PlanRunModel

logger = logging.getLogger(__name__)


class ChangeService:
    """
    Application Service quản lý toàn bộ vòng đời của kịch bản (Change):
    - CRUD cấu hình Change (tên, mô tả, blueprint, tham số inputs đã điền).
    - Quản lý tìm kiếm, filter theo blueprint hoặc tên.
    - Kích hoạt thực thi (Single / Batch Dispatch) qua PlanDispatcherService.
    """

    def __init__(
        self,
        repository: IChangeRepository,
        dispatcher_service: PlanDispatcherService,
        registry_service: Any | None = None,
    ) -> None:
        self.repo = repository
        self.dispatcher = dispatcher_service
        self.registry = registry_service

    def _to_detail_dto(self, model: ChangeModel) -> ChangeDetailDTO:
        last_run = None
        if model.plan_runs:
            latest = model.plan_runs[0]
            last_run = ChangeLastRunDTO(
                run_id=latest.id,
                workflow_id=latest.workflow_id,
                status=latest.status,
                started_at=latest.started_at,
                ended_at=latest.ended_at,
            )

        return ChangeDetailDTO(
            id=model.id,
            name=model.name,
            description=model.description,
            blueprint_id=model.blueprint_id,
            inputs=model.inputs or {},
            options_override=model.options_override,
            tags=model.tags or [],
            created_at=model.created_at,
            updated_at=model.updated_at,
            last_run=last_run,
        )

    def create_change(self, dto: CreateChangeDTO) -> ChangeDetailDTO:
        if not dto.name or not dto.name.strip():
            raise InvalidChangeDataError("Tên kịch bản (name) không được để trống.")
        if not dto.blueprint_id or not dto.blueprint_id.strip():
            raise InvalidChangeDataError("blueprint_id không được để trống.")

        model = self.repo.create(
            name=dto.name.strip(),
            blueprint_id=dto.blueprint_id.strip(),
            inputs=dto.inputs or {},
            description=dto.description.strip() if dto.description else None,
            options_override=dto.options_override,
            tags=dto.tags or [],
        )
        return self._to_detail_dto(model)

    def get_change(self, change_id: str) -> ChangeDetailDTO:
        model = self.repo.get_by_id(change_id)
        if not model:
            raise ChangeNotFoundError(f"Không tìm thấy kịch bản với ID '{change_id}'.")
        return self._to_detail_dto(model)

    def list_changes(
        self, filter_dto: ChangeFilterDTO
    ) -> tuple[list[ChangeDetailDTO], int]:
        models, total = self.repo.list_changes(
            blueprint_id=filter_dto.blueprint_id,
            search=filter_dto.search,
            tag=filter_dto.tag,
            limit=filter_dto.limit,
            offset=filter_dto.offset,
        )
        return [self._to_detail_dto(m) for m in models], total

    def update_change(self, change_id: str, dto: UpdateChangeDTO) -> ChangeDetailDTO:
        existing = self.repo.get_by_id(change_id)
        if not existing:
            raise ChangeNotFoundError(f"Không tìm thấy kịch bản với ID '{change_id}'.")

        updated = self.repo.update(
            change_id=change_id,
            name=dto.name.strip() if dto.name is not None else None,
            description=dto.description.strip() if dto.description is not None else None,
            inputs=dto.inputs,
            options_override=dto.options_override,
            tags=dto.tags,
        )
        if not updated:
            raise ChangeNotFoundError(f"Không tìm thấy kịch bản với ID '{change_id}'.")
        return self._to_detail_dto(updated)

    def delete_change(self, change_id: str) -> bool:
        success = self.repo.delete(change_id)
        if not success:
            raise ChangeNotFoundError(f"Không tìm thấy kịch bản với ID '{change_id}'.")
        return True

    async def dispatch_changes(
        self,
        change_ids: list[str],
        triggered_by: str = "api_user",
    ) -> BatchDispatchResultDTO:
        """
        Kích hoạt chạy danh sách các Change theo cơ chế Batch Processing độc lập.
        Mỗi Change được nạp từ DB và gửi qua luồng dispatch_plan của hệ thống.
        """
        if not change_ids:
            return BatchDispatchResultDTO(
                total=0,
                successful_count=0,
                failed_count=0,
                items=[],
            )

        changes = self.repo.get_by_ids(change_ids)
        changes_by_id = {c.id: c for c in changes}

        items: list[BatchDispatchResultItemDTO] = []
        successful_count = 0
        failed_count = 0

        now_str = datetime.datetime.now().strftime("%H:%M:%S")
        batch_id = f"batch-{uuid.uuid4().hex[:10]}" if len(change_ids) > 1 else None

        for cid in change_ids:
            change = changes_by_id.get(cid)
            if not change:
                failed_count += 1
                items.append(
                    BatchDispatchResultItemDTO(
                        change_id=cid,
                        change_name="Unknown",
                        blueprint_id="Unknown",
                        status="FAILED",
                        error_message=f"Không tìm thấy kịch bản với ID '{cid}'.",
                    )
                )
                continue

            try:
                # Kiểm tra tính hợp lệ của tham số so với Blueprint
                if self.registry:
                    try:
                        blueprint = self.registry.get_parsed_blueprint(change.blueprint_id)
                        if blueprint and blueprint.inputs:
                            inputs = change.inputs or {}
                            missing_fields = [
                                k for k in blueprint.inputs
                                if k not in inputs or inputs[k] is None or str(inputs[k]).strip() == ""
                            ]
                            if missing_fields:
                                raise InvalidChangeDataError(
                                    f"Blueprint mới yêu cầu thêm trường [{', '.join(missing_fields)}]. Vui lòng cập nhật kịch bản trước khi chạy."
                                )
                    except InvalidChangeDataError:
                        raise
                    except Exception as b_err:
                        logger.warning(f"Không thể kiểm tra schema blueprint '{change.blueprint_id}': {b_err}")

                # Xây dựng options_override nếu có
                options = None
                if change.options_override:
                    try:
                        options = BlueprintOptions(**change.options_override)
                    except Exception as err:
                        logger.warning(f"Không thể parse options_override của change {cid}: {err}")
                        options = None

                run_name = f"{change.name} - {now_str}"
                command = DispatchPlanCommand(
                    blueprint_id=change.blueprint_id,
                    run_name=run_name,
                    inputs=change.inputs or {},
                    options_override=options,
                    triggered_by=triggered_by,
                    change_id=change.id,
                    batch_id=batch_id,
                )

                # Gọi trực tiếp qua PlanDispatcherService hiện tại của hệ thống
                dispatch_res = await self.dispatcher.dispatch_plan(command)

                # Gán liên kết change_id vào bản ghi PlanRun trong Database
                if hasattr(self.repo, "session") and dispatch_res.workflow_id:
                    session = getattr(self.repo, "session")
                    run_record = (
                        session.query(PlanRunModel)
                        .filter(PlanRunModel.workflow_id == dispatch_res.workflow_id)
                        .first()
                    )
                    if run_record:
                        run_record.change_id = change.id
                        session.commit()

                successful_count += 1
                items.append(
                    BatchDispatchResultItemDTO(
                        change_id=change.id,
                        change_name=change.name,
                        blueprint_id=change.blueprint_id,
                        workflow_id=dispatch_res.workflow_id,
                        run_name=dispatch_res.run_name,
                        status="DISPATCHED",
                        message=dispatch_res.message,
                    )
                )

            except Exception as err:
                logger.exception(f"Lỗi khi dispatch kịch bản '{change.name}' ({cid}): {err}")
                failed_count += 1
                items.append(
                    BatchDispatchResultItemDTO(
                        change_id=change.id,
                        change_name=change.name,
                        blueprint_id=change.blueprint_id,
                        status="FAILED",
                        error_message=str(err),
                    )
                )

        return BatchDispatchResultDTO(
            total=len(change_ids),
            successful_count=successful_count,
            failed_count=failed_count,
            batch_id=batch_id,
            items=items,
        )
