from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import CheckConstraint, UniqueConstraint
from starlette.routing import Match

from app.core.communication import message_allowed, require_participant
from app.core.models import DirectConversation
from app.modules.communication_messages import setup


def test_message_route_actions_are_explicit():
    router = setup(None, None, None)

    def match(path, method):
        scope = {"type": "http", "method": method, "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)

    assert match("/messages/start", "POST") == "start"
    assert match("/messages/1/send", "POST") == "send"
    assert match("/messages/1/read", "POST") == "mark_read"
    assert match("/messages/1/archive", "POST") == "archive"
    assert match("/messages/1/unknown", "POST") is None


def test_conversation_uniqueness_and_self_pair():
    constraints = DirectConversation.__table__.constraints
    assert any(isinstance(item, UniqueConstraint) and {column.name for column in item.columns} == {"lower_user_id", "higher_user_id"} for item in constraints)
    assert any(isinstance(item, CheckConstraint) for item in constraints)


def test_nonparticipant_denied():
    with pytest.raises(HTTPException) as denied:
        require_participant(SimpleNamespace(get=lambda *_: None), 7, SimpleNamespace(id=3))
    assert denied.value.status_code == 404


def test_self_message_denied_before_database_access():
    assert not message_allowed(None, 4, 4)


def test_recipient_reception_policies():
    class Database:
        def __init__(self, policy):
            self.policy = policy
            self.lookups = 0

        def scalar(self, _statement):
            self.lookups += 1
            return 9 if self.lookups > 1 else None

        def get(self, model, _user_id):
            return SimpleNamespace(status="active") if model.__name__ == "User" else SimpleNamespace(message_policy=self.policy)

    assert message_allowed(Database("everyone"), 1, 2)
    assert not message_allowed(Database("nobody"), 1, 2)
    assert message_allowed(Database("following"), 1, 2)
