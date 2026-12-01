from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.routing import Match

from app.core.collaboration import can_view_project, public_project
from app.core.models import ContentReport, ModerationAction, ModerationPolicy, OrganizationProject, User
from app.core.moderation import PUBLIC_MODELS, account_status, report_intake_limit, require_permission, restriction_state, set_restriction, snapshot, transition, warn
from app.modules import moderation


def test_moderation_routes_and_methods():
    router = moderation.setup(None, None, None)
    def match(path, method):
        scope = {"type": "http", "method": method, "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)
    assert match("/admin/moderation", "GET") == "dashboard"
    assert match("/admin/moderation/reports/1/action", "POST") == "report_action"
    assert match("/admin/moderation/reports/1/action", "GET") is None
    assert match("/admin/moderation/targets/project/1", "POST") == "target_action"
    assert match("/admin/moderation/accounts/1", "POST") == "account_action"
    assert match("/admin/moderation/settings", "POST") == "update_configuration"
    assert match("/dashboard/moderation", "GET") == "personal"


def test_gate_and_staff_permissions(monkeypatch):
    actor = SimpleNamespace(id=1)
    settings = SimpleNamespace(moderation_enabled=False)
    with pytest.raises(HTTPException) as denied:
        require_permission(None, settings, actor, "moderation.read")
    assert denied.value.status_code == 404
    settings.moderation_enabled = True
    monkeypatch.setattr("app.core.moderation.has_permission", lambda db, uid, permission: permission in {"moderation.read", "moderation.manage"})
    assert require_permission(None, settings, actor, "moderation.manage") == actor
    with pytest.raises(HTTPException) as denied:
        require_permission(None, settings, actor, "moderation.enforce")
    assert denied.value.status_code == 403


def test_restriction_preserves_preexisting_owner_hidden_state():
    added = []
    db = SimpleNamespace(add=added.append)
    actor = SimpleNamespace(id=1)
    item = SimpleNamespace(id=9, author_id=2, hidden=True, moderation_hidden=False, moderation_previous_hidden=False, deleted_at=None)
    set_restriction(db, actor, "project_comment", item, True, "Reviewed content", 7)
    assert item.hidden and item.moderation_hidden and item.moderation_previous_hidden
    set_restriction(db, actor, "project_comment", item, False, "Decision reversed", 7)
    assert item.hidden and not item.moderation_hidden and not item.moderation_previous_hidden
    assert [row.action for row in added if isinstance(row, ModerationAction)] == ["restrict", "restore"]


def test_restriction_does_not_change_ownership_or_private_permissions():
    actor = SimpleNamespace(id=1)
    project = SimpleNamespace(id=5, owner_id=2, personal_owner_id=None, visibility="public", moderation_restricted=True)
    def get(model, key, **kwargs):
        if model is User:
            return SimpleNamespace(status="active")
        if model is OrganizationProject:
            return None
        return None
    db = SimpleNamespace(get=get)
    settings = SimpleNamespace(collaboration_enabled=True)
    assert not public_project(db, project)
    assert not can_view_project(db, settings, project, None)
    assert can_view_project(db, settings, project, 2)
    assert not can_view_project(db, settings, project, 3)
    assert project.owner_id == 2 and project.visibility == "public"


def test_report_lifecycle_and_case_audit():
    report = ContentReport(id=7, reporter_id=2, target_type="project", target_id=9, status="received", reason="spam")
    rows = []
    db = SimpleNamespace(add=rows.append)
    actor = SimpleNamespace(id=1)
    with pytest.raises(HTTPException):
        transition(db, actor, report, "resolved", "Premature decision")
    transition(db, actor, report, "in_review", "Begin review")
    transition(db, actor, report, "resolved", "Review complete")
    assert report.status == "resolved" and report.reviewer_id == actor.id
    assert [row.action for row in rows if isinstance(row, ModerationAction)] == ["in_review", "resolved"]


def test_message_evidence_has_no_conversation_snapshot():
    message = SimpleNamespace(body="Only the reported message", conversation_id=10)
    assert snapshot("message", message) is None
    assert restriction_state("message", message) is None
    with pytest.raises(HTTPException):
        set_restriction(None, SimpleNamespace(id=1), "message", message, True, "Reason")
    assert "message" not in PUBLIC_MODELS


def test_intake_policy_cannot_weaken_baseline_limit():
    settings = SimpleNamespace(moderation_enabled=True)
    policy = ModerationPolicy(id=1, intake_enabled=True, reports_per_hour=4)
    db = SimpleNamespace(get=lambda *args: policy)
    assert report_intake_limit(db, settings) == 4
    policy.reports_per_hour = 100
    assert report_intake_limit(db, settings) == 10
    policy.intake_enabled = False
    with pytest.raises(HTTPException) as denied:
        report_intake_limit(db, settings)
    assert denied.value.status_code == 503
    settings.moderation_enabled = False
    assert report_intake_limit(db, settings) == 10


def test_self_warning_and_self_suspension_are_rejected():
    actor = SimpleNamespace(id=1)
    with pytest.raises(HTTPException):
        warn(None, actor, actor.id, "Reason")
    with pytest.raises(HTTPException):
        account_status(None, actor, actor.id, "suspended", "Reason")
