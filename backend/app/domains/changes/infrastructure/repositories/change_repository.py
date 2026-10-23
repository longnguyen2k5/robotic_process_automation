from __future__ import annotations

from typing import Any

from backend.app.domains.changes.domain.interfaces.change_repository_interface import (
    IChangeRepository,
)
from backend.app.infrastructure.database.models import ChangeModel
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, selectinload


class ChangeRepository(IChangeRepository):
    """
    Triển khai IChangeRepository sử dụng SQLAlchemy Session.
    Cung cấp các thao tác CRUD và truy vấn với ChangeModel.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def create(
        self,
        name: str,
        blueprint_id: str,
        inputs: dict[str, Any],
        description: str | None = None,
        options_override: dict[str, Any] | None = None,
        tags: list[str] | None = None,
    ) -> ChangeModel:
        change = ChangeModel(
            name=name,
            blueprint_id=blueprint_id,
            inputs=inputs or {},
            description=description,
            options_override=options_override,
            tags=tags or [],
        )
        self.session.add(change)
        self.session.commit()
        self.session.refresh(change)
        return change

    def get_by_id(self, change_id: str) -> ChangeModel | None:
        stmt = (
            select(ChangeModel)
            .where(ChangeModel.id == change_id)
            .options(selectinload(ChangeModel.plan_runs))
        )
        return self.session.scalars(stmt).first()

    def get_by_ids(self, change_ids: list[str]) -> list[ChangeModel]:
        if not change_ids:
            return []
        stmt = (
            select(ChangeModel)
            .where(ChangeModel.id.in_(change_ids))
            .options(selectinload(ChangeModel.plan_runs))
        )
        return list(self.session.scalars(stmt).all())

    def list_changes(
        self,
        blueprint_id: str | None = None,
        search: str | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ChangeModel], int]:
        stmt = select(ChangeModel).options(selectinload(ChangeModel.plan_runs))
        count_stmt = select(func.count(ChangeModel.id))

        if blueprint_id:
            stmt = stmt.where(ChangeModel.blueprint_id == blueprint_id)
            count_stmt = count_stmt.where(ChangeModel.blueprint_id == blueprint_id)

        if search and search.strip():
            term = f"%{search.strip()}%"
            stmt = stmt.where(ChangeModel.name.ilike(term))
            count_stmt = count_stmt.where(ChangeModel.name.ilike(term))

        # Query total count
        total = self.session.scalar(count_stmt) or 0

        # Sort and pagination
        stmt = stmt.order_by(desc(ChangeModel.created_at)).offset(offset).limit(limit)
        items = list(self.session.scalars(stmt).all())

        return items, total

    def update(
        self,
        change_id: str,
        name: str | None = None,
        description: str | None = None,
        inputs: dict[str, Any] | None = None,
        options_override: dict[str, Any] | None = None,
        tags: list[str] | None = None,
    ) -> ChangeModel | None:
        change = self.get_by_id(change_id)
        if not change:
            return None

        if name is not None:
            change.name = name
        if description is not None:
            change.description = description
        if inputs is not None:
            change.inputs = inputs
        if options_override is not None:
            change.options_override = options_override
        if tags is not None:
            change.tags = tags

        self.session.commit()
        self.session.refresh(change)
        return change

    def delete(self, change_id: str) -> bool:
        change = self.get_by_id(change_id)
        if not change:
            return False

        self.session.delete(change)
        self.session.commit()
        return True
