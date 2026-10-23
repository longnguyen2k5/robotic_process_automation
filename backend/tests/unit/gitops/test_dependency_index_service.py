import pytest
from backend.app.domains.gitops.application.dependency_index_service import (
    DependencyIndexService,
)
from backend.app.infrastructure.database.base_model import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


def test_extract_dependencies_from_blueprint_dict():
    bp_dict = {
        "blueprint_id": "blueprints/order_food",
        "fallback_blueprint_id": "blueprints/fallback_sms",
        "actions": {
            "init": [{"action_id": "actions/auth/login"}],
            "process": [
                {
                    "action_id": "actions/food/select_restaurant",
                    "compensate": {"action_id": "actions/food/cancel_selection"},
                },
                {"action_id": "actions/payment/checkout"},
            ],
            "end": [{"action_id": "actions/notify/send_email"}],
        },
    }

    caller_id, caller_type, callees = (
        DependencyIndexService.extract_dependencies_from_dict(bp_dict)
    )

    assert caller_id == "blueprints/order_food"
    assert caller_type == "BLUEPRINT"

    callee_ids = [c[0] for c in callees]
    assert "actions/auth/login" in callee_ids
    assert "actions/food/select_restaurant" in callee_ids
    assert "actions/food/cancel_selection" in callee_ids
    assert "actions/payment/checkout" in callee_ids
    assert "actions/notify/send_email" in callee_ids
    assert "blueprints/fallback_sms" in callee_ids
    assert len(callee_ids) == 6


def test_extract_dependencies_from_action_dict():
    act_dict = {
        "action_id": "actions/auth/login",
        "interceptors": [{"step_id": "steps/close_popup.json"}],
        "steps": [
            {"step_id": "steps/goto_url.json"},
            {"step_id": "steps/fill_username.json"},
            {"step_id": "steps/fill_password.json"},
            {"step_id": "steps/click_submit.json"},
        ],
    }

    caller_id, caller_type, callees = (
        DependencyIndexService.extract_dependencies_from_dict(act_dict)
    )

    assert caller_id == "actions/auth/login"
    assert caller_type == "ACTION"

    callee_ids = [c[0] for c in callees]
    assert "steps/close_popup.json" in callee_ids
    assert "steps/goto_url.json" in callee_ids
    assert "steps/fill_username.json" in callee_ids
    assert "steps/fill_password.json" in callee_ids
    assert "steps/click_submit.json" in callee_ids
    assert len(callee_ids) == 5


def test_reindex_and_reverse_lookup_query(test_db):
    # Blueprint A gọi actions/core/login
    DependencyIndexService.reindex_caller(
        test_db,
        caller_id="blueprints/bp_alpha",
        caller_type="BLUEPRINT",
        callees=[
            ("actions/core/login", "ACTION"),
            ("actions/alpha/step1", "ACTION"),
        ],
    )

    # Blueprint B cũng gọi actions/core/login
    DependencyIndexService.reindex_caller(
        test_db,
        caller_id="blueprints/bp_beta",
        caller_type="BLUEPRINT",
        callees=[
            ("actions/core/login", "ACTION"),
            ("actions/beta/step2", "ACTION"),
        ],
    )

    test_db.commit()

    # Truy vấn ngược (Impact Analysis): Ai đang gọi 'actions/core/login'?
    callers, total = DependencyIndexService.get_callers(
        test_db, callee_id="actions/core/login"
    )
    assert total == 2
    assert len(callers) == 2
    caller_ids = [c.caller_id for c in callers]
    assert "blueprints/bp_alpha" in caller_ids
    assert "blueprints/bp_beta" in caller_ids

    # Truy vấn xuôi: Blueprint A phụ thuộc vào những gì?
    callees, total_callees = DependencyIndexService.get_callees(
        test_db, caller_id="blueprints/bp_alpha"
    )
    assert total_callees == 2
    callee_ids = [c.callee_id for c in callees]
    assert "actions/core/login" in callee_ids
    assert "actions/alpha/step1" in callee_ids


def test_reindex_upsert_behavior(test_db):
    # Ban đầu Blueprint X gọi action_1 và action_2
    DependencyIndexService.reindex_caller(
        test_db,
        caller_id="blueprints/bp_x",
        caller_type="BLUEPRINT",
        callees=[
            ("actions/act_1", "ACTION"),
            ("actions/act_2", "ACTION"),
        ],
    )
    test_db.commit()

    callers_act1, _ = DependencyIndexService.get_callers(test_db, "actions/act_1")
    assert len(callers_act1) == 1

    # Cập nhật Blueprint X: bỏ act_1, thêm act_3 (UPSERT xóa cũ thêm mới)
    DependencyIndexService.reindex_caller(
        test_db,
        caller_id="blueprints/bp_x",
        caller_type="BLUEPRINT",
        callees=[
            ("actions/act_2", "ACTION"),
            ("actions/act_3", "ACTION"),
        ],
    )
    test_db.commit()

    # act_1 không còn ai gọi
    callers_act1_after, total_1 = DependencyIndexService.get_callers(
        test_db, "actions/act_1"
    )
    assert total_1 == 0
    assert len(callers_act1_after) == 0

    # act_3 đã có bp_x gọi
    callers_act3, total_3 = DependencyIndexService.get_callers(
        test_db, "actions/act_3"
    )
    assert total_3 == 1
    assert callers_act3[0].caller_id == "blueprints/bp_x"


def test_dependency_graph_export(test_db):
    DependencyIndexService.reindex_caller(
        test_db,
        caller_id="blueprints/bp_demo",
        caller_type="BLUEPRINT",
        callees=[("actions/login", "ACTION")],
    )
    test_db.commit()

    graph = DependencyIndexService.get_dependency_graph(test_db)
    assert graph["total_nodes"] == 2
    assert graph["total_edges"] == 1
    node_ids = [n["id"] for n in graph["nodes"]]
    assert "blueprints/bp_demo" in node_ids
    assert "actions/login" in node_ids
    assert graph["edges"][0]["source"] == "blueprints/bp_demo"
    assert graph["edges"][0]["target"] == "actions/login"
