from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import Index
from starlette.routing import Match

from app.core.communication import require_feature, require_project_writable
from app.core.models import ProjectComment, ReleaseComment
from app.modules.communication_comments import setup


def test_comment_routes_are_explicit():
    router = setup(None, None, None)

    def match(path, method):
        scope = {"type": "http", "method": method, "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)

    assert match("/communication/projects/1/comments", "GET") == "listing"
    assert match("/communication/releases/2/comments/create", "POST") == "create"
    assert match("/communication/projects/1/comments/3/edit", "POST") == "edit"
    assert match("/communication/releases/2/comments/3/delete", "POST") == "delete"
    assert match("/communication/projects/1/comments/3/unknown", "POST") is None


def test_parent_indexes_and_tombstones():
    for model, parent in ((ProjectComment, "project_id"), (ReleaseComment, "release_id")):
        assert {"root_id", "reply_to_id", "deleted_at", "hidden", parent}.issubset(model.__table__.columns.keys())
        assert any(isinstance(item, Index) and {parent, "root_id", "id"}.issubset({column.name for column in item.columns}) for item in model.__table__.indexes)


def test_feature_and_archived_project_policy():
    with pytest.raises(HTTPException) as disabled:
        require_feature(SimpleNamespace(communication_enabled=False, project_comments_enabled=True), "project_comments_enabled")
    assert disabled.value.status_code == 404
    with pytest.raises(HTTPException) as archived:
        require_project_writable(SimpleNamespace(development_status="archived"))
    assert archived.value.status_code == 409
