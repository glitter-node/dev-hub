from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import CheckConstraint, UniqueConstraint
from starlette.routing import Match

from app.core.communication import require_feature
from app.core.models import CommunicationPreference, ContentReport, UserBlock
from app.modules.communication_controls import report_target, setup


def test_control_routes_are_explicit():
    router = setup(None, None, None)

    def match(path, method):
        scope = {"type": "http", "method": method, "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)

    assert match("/communication/settings", "GET") == "preferences"
    assert match("/communication/settings", "POST") == "save_preferences"
    assert match("/communication/blocks", "POST") == "block"
    assert match("/communication/blocks/1/remove", "POST") == "unblock"
    assert match("/communication/reports/message/7", "GET") == "report_form"
    assert match("/communication/reports/message/7", "POST") == "report"
    assert match("/admin/communication/reports", "GET") == "received_reports"
    assert match("/admin/communication/reports/7", "GET") == "report_detail"
    assert match("/admin/communication/release-notifications", "GET") == "release_notification_jobs"
    assert match("/communication/reports/message/7", "DELETE") is None


def test_block_and_report_database_constraints():
    assert any(isinstance(item, CheckConstraint) for item in UserBlock.__table__.constraints)
    assert {"blocker_id", "blocked_id"} == set(UserBlock.__table__.primary_key.columns.keys())
    assert any(isinstance(item, UniqueConstraint) and {column.name for column in item.columns} == {"reporter_id", "target_type", "target_id"} for item in ContentReport.__table__.constraints)
    assert CommunicationPreference.__table__.columns["message_policy"].default.arg == "following"


def test_inaccessible_report_target_is_hidden():
    with pytest.raises(HTTPException) as denied:
        report_target(SimpleNamespace(get=lambda *_: None), SimpleNamespace(id=3), "message", 9)
    assert denied.value.status_code == 404


@pytest.mark.parametrize("kind", ("discussion", "discussion_reply", "project_comment", "release_comment"))
def test_moderation_restricted_report_target_is_hidden(kind):
    item = SimpleNamespace(hidden=False, moderation_hidden=True, deleted_at=None)
    with pytest.raises(HTTPException) as denied:
        report_target(SimpleNamespace(get=lambda *_: item), SimpleNamespace(id=3), kind, 9)
    assert denied.value.status_code == 404


def test_control_gate_blocks_before_database_access():
    with pytest.raises(HTTPException) as denied:
        require_feature(SimpleNamespace(communication_enabled=False))
    assert denied.value.status_code == 404
