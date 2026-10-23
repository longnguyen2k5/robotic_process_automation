import pytest
from sqlalchemy.orm import Session

from backend.app.domains.changes.infrastructure.repositories.change_repository import (
    ChangeRepository,
)
from backend.app.infrastructure.database.models import PlanRunModel


def test_change_repository_crud(db_session: Session):
    repo = ChangeRepository(db_session)

    # 1. Create
    change = repo.create(
        name="Crawl Shopee Daily",
        blueprint_id="blueprints/shopee.yaml",
        inputs={"keyword": "laptop", "limit": 10},
        description="Thu thập giá laptop hàng ngày",
        tags=["ecommerce", "shopee"],
    )
    assert change.id is not None
    assert change.name == "Crawl Shopee Daily"
    assert change.blueprint_id == "blueprints/shopee.yaml"
    assert change.inputs["keyword"] == "laptop"
    assert "ecommerce" in change.tags

    # 2. Get by ID
    fetched = repo.get_by_id(change.id)
    assert fetched is not None
    assert fetched.id == change.id
    assert fetched.name == "Crawl Shopee Daily"

    # 3. Update
    updated = repo.update(
        change_id=change.id,
        name="Crawl Shopee Updated",
        inputs={"keyword": "mouse", "limit": 5},
    )
    assert updated is not None
    assert updated.name == "Crawl Shopee Updated"
    assert updated.inputs["keyword"] == "mouse"

    # 4. List with search and filter
    items, total = repo.list_changes(blueprint_id="blueprints/shopee.yaml")
    assert total == 1
    assert len(items) == 1
    assert items[0].name == "Crawl Shopee Updated"

    items_search, total_search = repo.list_changes(search="Updated")
    assert total_search == 1

    items_none, total_none = repo.list_changes(search="Nonexistent")
    assert total_none == 0

    # 5. Delete
    deleted = repo.delete(change.id)
    assert deleted is True
    assert repo.get_by_id(change.id) is None


def test_change_repository_batch_get(db_session: Session):
    repo = ChangeRepository(db_session)
    c1 = repo.create(name="Task 1", blueprint_id="bp1.yaml", inputs={"a": 1})
    c2 = repo.create(name="Task 2", blueprint_id="bp2.yaml", inputs={"b": 2})

    results = repo.get_by_ids([c1.id, c2.id, "non-existent"])
    assert len(results) == 2
    ids = {c.id for c in results}
    assert c1.id in ids
    assert c2.id in ids


def test_change_plan_run_relationship(db_session: Session):
    repo = ChangeRepository(db_session)
    change = repo.create(name="Parent Task", blueprint_id="bp.yaml", inputs={})

    # Tạo một PlanRun gắn với change_id
    plan_run = PlanRunModel(
        workflow_id="wf_test_rel_123",
        blueprint_id="bp.yaml",
        run_name="Run for Parent Task",
        change_id=change.id,
        status="SUCCESS",
    )
    db_session.add(plan_run)
    db_session.commit()

    fetched = repo.get_by_id(change.id)
    assert fetched is not None
    assert len(fetched.plan_runs) == 1
    assert fetched.plan_runs[0].workflow_id == "wf_test_rel_123"

    # Khi xóa change, plan_run vẫn còn và change_id thành NULL
    repo.delete(change.id)
    orphan_run = (
        db_session.query(PlanRunModel)
        .filter(PlanRunModel.workflow_id == "wf_test_rel_123")
        .first()
    )
    assert orphan_run is not None
    assert orphan_run.change_id is None
