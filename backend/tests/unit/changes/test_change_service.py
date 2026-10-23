from unittest.mock import AsyncMock
import pytest
from sqlalchemy.orm import Session

from backend.app.domains.changes.application.dtos.change_dtos import (
    CreateChangeDTO,
    UpdateChangeDTO,
)
from backend.app.domains.changes.application.services.change_service import (
    ChangeService,
)
from backend.app.domains.changes.domain.exceptions import (
    ChangeNotFoundError,
    InvalidChangeDataError,
)
from backend.app.domains.changes.infrastructure.repositories.change_repository import (
    ChangeRepository,
)
from backend.app.domains.dispatcher.application.dtos.dispatch_dtos import (
    DispatchResultDTO,
)
from backend.app.infrastructure.database.models import PlanRunModel


@pytest.fixture
def mock_dispatcher():
    dispatcher = AsyncMock()
    dispatcher.dispatch_plan.return_value = DispatchResultDTO(
        workflow_id="wf_change_dispatch_123",
        blueprint_id="blueprints/test.yaml",
        run_name="Test Run",
        status="RUNNING",
    )
    return dispatcher


@pytest.fixture
def change_service(db_session: Session, mock_dispatcher):
    repo = ChangeRepository(db_session)
    return ChangeService(repository=repo, dispatcher_service=mock_dispatcher)


def test_create_and_get_change(change_service):
    dto = CreateChangeDTO(
        name="Order Sync",
        blueprint_id="blueprints/order.yaml",
        inputs={"date": "2026-09-16"},
        description="Sync daily orders",
    )
    res = change_service.create_change(dto)
    assert res.id is not None
    assert res.name == "Order Sync"
    assert res.inputs["date"] == "2026-09-16"

    fetched = change_service.get_change(res.id)
    assert fetched.id == res.id
    assert fetched.name == "Order Sync"


def test_create_change_invalid_data(change_service):
    with pytest.raises(InvalidChangeDataError):
        change_service.create_change(
            CreateChangeDTO(name="", blueprint_id="bp.yaml", inputs={})
        )

    with pytest.raises(InvalidChangeDataError):
        change_service.create_change(
            CreateChangeDTO(name="Valid Name", blueprint_id="", inputs={})
        )


def test_update_and_delete_change(change_service):
    dto = CreateChangeDTO(
        name="Old Name",
        blueprint_id="bp.yaml",
        inputs={"x": 1},
    )
    res = change_service.create_change(dto)

    updated = change_service.update_change(
        res.id,
        UpdateChangeDTO(name="New Name", inputs={"x": 99}),
    )
    assert updated.name == "New Name"
    assert updated.inputs["x"] == 99

    assert change_service.delete_change(res.id) is True
    with pytest.raises(ChangeNotFoundError):
        change_service.get_change(res.id)


@pytest.mark.asyncio
async def test_dispatch_changes_batch(change_service, mock_dispatcher, db_session: Session):
    c1 = change_service.create_change(
        CreateChangeDTO(name="Batch 1", blueprint_id="bp1.yaml", inputs={"val": 10})
    )
    c2 = change_service.create_change(
        CreateChangeDTO(name="Batch 2", blueprint_id="bp2.yaml", inputs={"val": 20})
    )

    # Giả lập bản ghi PlanRun trước khi link change_id
    mock_dispatcher.dispatch_plan.side_effect = [
        DispatchResultDTO(workflow_id="wf_batch_1", blueprint_id="bp1.yaml", status="RUNNING"),
        DispatchResultDTO(workflow_id="wf_batch_2", blueprint_id="bp2.yaml", status="RUNNING"),
    ]
    db_session.add(PlanRunModel(workflow_id="wf_batch_1", blueprint_id="bp1.yaml"))
    db_session.add(PlanRunModel(workflow_id="wf_batch_2", blueprint_id="bp2.yaml"))
    db_session.commit()

    result = await change_service.dispatch_changes([c1.id, c2.id])

    assert result.total == 2
    assert result.successful_count == 2
    assert result.failed_count == 0
    assert len(result.items) == 2
    assert result.items[0].status == "DISPATCHED"
    assert result.items[1].status == "DISPATCHED"

    # Kiểm tra change_id đã được gắn vào PlanRun tương ứng
    run1 = db_session.query(PlanRunModel).filter_by(workflow_id="wf_batch_1").first()
    run2 = db_session.query(PlanRunModel).filter_by(workflow_id="wf_batch_2").first()
    assert run1.change_id == c1.id
    assert run2.change_id == c2.id


@pytest.mark.asyncio
async def test_dispatch_change_missing_blueprint_inputs(db_session: Session, mock_dispatcher):
    from unittest.mock import MagicMock
    from backend.app.domains.compiler.application.dtos.parsed_blueprint import ParsedBlueprintDTO

    mock_registry = MagicMock()
    mock_bp = MagicMock(spec=ParsedBlueprintDTO)
    mock_bp.inputs = ["target_url", "pizza_size", "customer_name"]
    mock_registry.get_parsed_blueprint.return_value = mock_bp

    repo = ChangeRepository(db_session)
    service = ChangeService(
        repository=repo,
        dispatcher_service=mock_dispatcher,
        registry_service=mock_registry,
    )

    # Change thiếu pizza_size
    c = service.create_change(
        CreateChangeDTO(
            name="Incomplete Order",
            blueprint_id="blueprints/pizza.yaml",
            inputs={"target_url": "https://example.com", "customer_name": "Alice"},
        )
    )

    result = await service.dispatch_changes([c.id])
    assert result.total == 1
    assert result.failed_count == 1
    assert result.successful_count == 0
    assert result.items[0].status == "FAILED"
    assert "pizza_size" in result.items[0].error_message
