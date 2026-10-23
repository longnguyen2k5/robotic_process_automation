from __future__ import annotations

import datetime
from typing import Any

from backend.app.infrastructure.database.base_model import (
    Base,
    TimestampMixin,
    generate_uuid,
)
from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

# Sử dụng JSON chuẩn của SQLAlchemy (tự động fallback nếu ko phải PostgreSQL)
JSON_TYPE = JSON().with_variant(JSONB, "postgresql")


class ChangeModel(Base, TimestampMixin):
    """
    Bảng lưu trữ kịch bản / intent cấu hình (Change).
    Đại diện cho một Blueprint đã được người dùng điền đầy đủ các tham số (inputs)
    và đặt tên gợi nhớ để quản lý, tìm kiếm, tái sử dụng hoặc chạy batch.
    """

    __tablename__ = "changes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True, doc="Tên gợi nhớ của Change"
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Mô tả chi tiết kịch bản"
    )
    blueprint_id: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False, doc="ID của Blueprint YAML"
    )
    inputs: Mapped[dict[str, Any]] = mapped_column(
        JSON_TYPE, default=dict, nullable=False, doc="Các giá trị tham số đã điền"
    )
    options_override: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Cấu hình override (video, options) nếu có"
    )
    tags: Mapped[list[str] | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Danh sách tags phân loại"
    )

    # Relationships
    plan_runs: Mapped[list[PlanRunModel]] = relationship(
        "PlanRunModel",
        back_populates="change",
        order_by="desc(PlanRunModel.started_at)",
    )


class PlanRunModel(Base, TimestampMixin):
    """
    Bảng lưu trữ thông tin thực thi tổng quát của một Plan / Blueprint Workflow.
    Tương ứng với PlanResultDTO và thông tin theo dõi Workflow.
    """

    __tablename__ = "plan_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    change_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("changes.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
        doc="ID của Change khởi tạo phiên chạy này (nếu có)",
    )
    schedule_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("schedules.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
        doc="ID của Schedule khởi tạo phiên chạy này (nếu có)",
    )
    batch_id: Mapped[str | None] = mapped_column(
        String(50),
        index=True,
        nullable=True,
        doc="Định danh nhóm batch khi kích hoạt hàng loạt",
    )
    workflow_id: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False, doc="ID của Temporal Workflow"
    )
    blueprint_id: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False, doc="Định danh Blueprint YAML"
    )
    run_name: Mapped[str | None] = mapped_column(
        String(255), nullable=True, doc="Tên gợi nhớ của phiên chạy"
    )

    # Trạng thái thực thi
    status: Mapped[str] = mapped_column(
        String(50),
        default="RUNNING",
        index=True,
        nullable=False,
        doc="RUNNING | SUCCESS | SUCCESS_VIA_FALLBACK | FAILED | ROLLED_BACK | ROLLBACK_FAILED | CANCELLED",
    )

    # Dữ liệu I/O & Ngữ cảnh
    inputs: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Dữ liệu đầu vào cho Plan (PlanRunInput.inputs)"
    )
    final_context: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Toàn bộ Context/Outputs khi kết thúc Workflow"
    )

    # Báo cáo lỗi tổng quát
    failed_action_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True, doc="Action gây ra lỗi dừng luồng"
    )
    error_message: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Nội dung thông báo lỗi chi tiết"
    )

    # Thời gian & Thông tin Fallback
    total_duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_fallback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    fallback_blueprint_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    triggered_by: Mapped[str | None] = mapped_column(
        String(100), nullable=True, doc="Người kích hoạt: operator, cron, webhook..."
    )

    started_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    ended_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    change: Mapped[ChangeModel | None] = relationship(
        "ChangeModel",
        back_populates="plan_runs",
    )
    schedule: Mapped[ScheduleModel | None] = relationship(
        "ScheduleModel",
        backref="plan_runs",
    )
    action_results: Mapped[list[ActionResultModel]] = relationship(
        "ActionResultModel",
        back_populates="plan_run",
        cascade="all, delete-orphan",
        order_by="ActionResultModel.execution_order",
    )
    snapshots: Mapped[list[WorkflowQuerySnapshotModel]] = relationship(
        "WorkflowQuerySnapshotModel",
        back_populates="plan_run",
        cascade="all, delete-orphan",
        order_by="WorkflowQuerySnapshotModel.queried_at",
    )


class ActionResultModel(Base, TimestampMixin):
    """
    Bảng lưu trữ kết quả thực thi từng Action trong Blueprint.
    Tương ứng với ActionResultDTO.
    """

    __tablename__ = "action_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    plan_run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("plan_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    # Định danh tương quan
    action_name: Mapped[str] = mapped_column(
        String(255), nullable=False, doc="Tên node trong Blueprint"
    )
    action_id: Mapped[str] = mapped_column(
        String(255), nullable=False, doc="Đường dẫn file Action YAML"
    )
    execution_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False, doc="Thứ tự thực thi trong Plan"
    )

    # Trạng thái
    status: Mapped[str] = mapped_column(
        String(50), nullable=False, doc="SUCCESS | FAILED | SKIPPED"
    )

    # Error handling & Saga
    error_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True, doc="BUSINESS | SYSTEM"
    )
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    outputs: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Dữ liệu kết quả do Action xuất ra"
    )
    has_crossed_commit_point: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False, doc="Đã qua điểm commit Saga"
    )

    # Frontend UI reporting & Audit artifacts
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    screenshot_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Relationships
    plan_run: Mapped[PlanRunModel] = relationship(
        "PlanRunModel", back_populates="action_results"
    )
    step_results: Mapped[list[StepResultModel]] = relationship(
        "StepResultModel",
        back_populates="action_result",
        cascade="all, delete-orphan",
        order_by="StepResultModel.step_order",
    )


class StepResultModel(Base, TimestampMixin):
    """
    [MACRO] Bảng lưu trữ báo cáo tổng quát của từng Step trong một Action.
    Tương ứng với StepResultDTO.
    """

    __tablename__ = "step_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    action_result_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("action_results.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    step_order: Mapped[int] = mapped_column(Integer, nullable=False, doc="Thứ tự step")
    step_id: Mapped[str] = mapped_column(
        String(255), nullable=False, doc="ID / Handler của Step"
    )

    status: Mapped[str] = mapped_column(
        String(50), nullable=False, doc="SUCCESS | FAILED | SKIPPED"
    )
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    assigned_data: Mapped[Any | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Kết quả gom nhóm sau step"
    )
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    action_result: Mapped[ActionResultModel] = relationship(
        "ActionResultModel", back_populates="step_results"
    )
    iterations: Mapped[list[StepIterationResultModel]] = relationship(
        "StepIterationResultModel",
        back_populates="step_result",
        cascade="all, delete-orphan",
        order_by="StepIterationResultModel.loop_index",
    )


class StepIterationResultModel(Base, TimestampMixin):
    """
    [MICRO] Bảng lưu trữ kết quả của một vòng lặp nguyên tử bên trong Step.
    Tương ứng với StepIterationResultDTO.
    """

    __tablename__ = "step_iteration_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    step_result_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("step_results.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    loop_index: Mapped[int] = mapped_column(
        Integer, nullable=False, doc="Chỉ số vòng lặp (0, 1, 2...)"
    )
    loop_item_repr: Mapped[str] = mapped_column(
        String(255), nullable=False, doc="Đại diện item: vd 'row_1', 'url_01'"
    )

    status: Mapped[str] = mapped_column(
        String(50), nullable=False, doc="SUCCESS | FAILED"
    )
    duration_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    extracted_data: Mapped[Any | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Dữ liệu trích xuất của lần lặp này"
    )

    # Relationships
    step_result: Mapped[StepResultModel] = relationship(
        "StepResultModel", back_populates="iterations"
    )


class WorkflowQuerySnapshotModel(Base, TimestampMixin):
    """
    Bảng lưu vết thông tin tiến trình truy vấn từ Temporal workflow.query
    (Realtime Progress, Current Node, Heartbeats, Context Snapshots).
    """

    __tablename__ = "workflow_query_snapshots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    workflow_id: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False, doc="Temporal Workflow ID"
    )
    plan_run_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("plan_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )

    query_type: Mapped[str] = mapped_column(
        String(100),
        default="get_progress",
        nullable=False,
        doc="get_progress | get_status | get_context | current_action",
    )
    status: Mapped[str | None] = mapped_column(
        String(50), nullable=True, doc="Trạng thái hiện tại lúc query"
    )
    current_node_name: Mapped[str | None] = mapped_column(
        String(255), nullable=True, doc="Tên node đang chạy tại thời điểm query"
    )
    progress_percent: Mapped[float | None] = mapped_column(
        Float, nullable=True, doc="Tiến độ hoàn thành (%)"
    )

    context_snapshot: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Ảnh chụp nhanh biến ngữ cảnh"
    )
    payload: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Dữ liệu thô trả về từ query"
    )

    queried_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    plan_run: Mapped[PlanRunModel | None] = relationship(
        "PlanRunModel", back_populates="snapshots"
    )


class DependencyLinkModel(Base, TimestampMixin):
    """
    Bảng Mục lục quan hệ phụ thuộc (Dependency Graph Index) giữa các kịch bản GitOps.
    Lưu quan hệ hai chiều giữa caller (Blueprint hoặc Action) và callee (Action hoặc Step).
    Tối ưu hóa cho truy vấn ngược siêu tốc (Reverse lookup: Ai đang gọi file này?).
    """

    __tablename__ = "dependency_links"

    caller_id: Mapped[str] = mapped_column(
        String(255),
        primary_key=True,
        index=True,
        doc="ID của thành phần gọi (Vd: blueprints/order_food hoặc actions/login)",
    )
    callee_id: Mapped[str] = mapped_column(
        String(255),
        primary_key=True,
        index=True,
        doc="ID của thành phần được gọi (Vd: actions/login hoặc steps/click)",
    )
    caller_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="BLUEPRINT",
        doc="Loại caller: BLUEPRINT | ACTION",
    )
    callee_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="ACTION",
        doc="Loại callee: ACTION | STEP | BLUEPRINT",
    )


class ScheduleModel(Base, TimestampMixin):
    """
    Bảng lưu trữ thông tin lịch trình hẹn giờ chạy Blueprint / Change (Temporal Schedules).
    Đồng bộ cấu hình và trạng thái giữa Hệ thống Web và Temporal Server.
    """

    __tablename__ = "schedules"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    name: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True, doc="Tên gợi nhớ của Lịch trình"
    )
    description: Mapped[str | None] = mapped_column(
        Text, nullable=True, doc="Mô tả chi tiết mục đích lịch trình"
    )
    blueprint_id: Mapped[str] = mapped_column(
        String(255), index=True, nullable=False, doc="ID của Blueprint YAML cần chạy"
    )
    change_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("changes.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
        doc="ID của Change liên kết (nếu hẹn giờ theo Change)",
    )
    inputs: Mapped[dict[str, Any]] = mapped_column(
        JSON_TYPE, default=dict, nullable=False, doc="Tham số inputs đầu vào cho Plan"
    )
    options_override: Mapped[dict[str, Any] | None] = mapped_column(
        JSON_TYPE, nullable=True, doc="Tùy chọn ghi đè options"
    )
    task_queue: Mapped[str] = mapped_column(
        String(100), nullable=False, doc="Task queue chỉ định thực thi"
    )
    temporal_schedule_id: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False, doc="ID định danh Schedule trên Temporal Server"
    )
    schedule_type: Mapped[str] = mapped_column(
        String(50), nullable=False, default="CRON", doc="CRON | INTERVAL | ONE_OFF"
    )
    cron_expression: Mapped[str | None] = mapped_column(
        String(100), nullable=True, doc="Biểu thức cron (vd: '0 8 * * *')"
    )
    interval_seconds: Mapped[int | None] = mapped_column(
        Integer, nullable=True, doc="Khoảng thời gian lặp lại theo giây (nếu INTERVAL)"
    )
    one_off_target_time: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, doc="Thời điểm chạy chỉ định (nếu ONE_OFF)"
    )
    overlap_policy: Mapped[str] = mapped_column(
        String(50), default="BUFFER_ONE", nullable=False, doc="SKIP | BUFFER_ONE | CANCEL_OTHER"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, doc="Trạng thái kích hoạt (True: active, False: paused)"
    )
    last_run_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, doc="Thời điểm kích hoạt lần gần nhất"
    )
    next_run_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, doc="Thời điểm dự kiến chạy lần tiếp theo"
    )

    # Relationships
    change: Mapped[ChangeModel | None] = relationship(
        "ChangeModel",
    )


