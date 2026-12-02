from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import CheckConstraint, UniqueConstraint
from starlette.routing import Match
from starlette.datastructures import QueryParams

from app.core.communication import bounded_text, page_number, require_feature
from app.core.models import DirectConversation, UserBlock
from app.modules import communication_discussions


def test_discussion_route_precedence_and_explicit_actions():
    router = communication_discussions.setup(None, None, None)

    def match(path, method):
        scope = {"type": "http", "method": method, "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)

    prefix = "/projects/alex/example/discussions"
    assert match(f"{prefix}/create", "POST") == "create"
    assert match(f"{prefix}/7/reply", "POST") == "reply"
    assert match(f"{prefix}/7/pin", "POST") == "manage"
    assert match(f"{prefix}/7/replies/9/edit", "POST") == "edit_reply"
    assert match(f"{prefix}/7/unknown", "POST") is None


def test_communication_gate_and_text_limits():
    settings = SimpleNamespace(communication_enabled=False, discussions_enabled=True)
    with pytest.raises(HTTPException) as error:
        require_feature(settings, "discussions_enabled")
    assert error.value.status_code == 404
    settings.communication_enabled = True
    require_feature(settings, "discussions_enabled")
    for invalid in ("", "  ", "x" * 6, "hi\x00there"):
        with pytest.raises(HTTPException):
            bounded_text(invalid, 5)
    assert bounded_text(" 한글 \n", 5) == "한글"


def test_bounded_pagination():
    assert page_number(SimpleNamespace(query_params=QueryParams("page=999999"))) == 10000
    assert page_number(SimpleNamespace(query_params=QueryParams("page=1000000"))) == 1
    assert page_number(SimpleNamespace(query_params=QueryParams("page=-2"))) == 1


def test_conversation_pair_and_block_constraints():
    assert any(isinstance(item, UniqueConstraint) and {column.name for column in item.columns} == {"lower_user_id", "higher_user_id"} for item in DirectConversation.__table__.constraints)
    assert any(isinstance(item, CheckConstraint) for item in UserBlock.__table__.constraints)
