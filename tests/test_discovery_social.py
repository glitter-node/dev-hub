from urllib.parse import urlencode

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from app.modules.discovery_social import like_pattern, page_values, search_term
from app.core.models import DeveloperFollow, ProjectBookmark, ProjectLike
from sqlalchemy import CheckConstraint, UniqueConstraint


def request_with_query(**values):
    return Request({"type": "http", "method": "GET", "scheme": "https", "server": ("testserver", 443), "path": "/discover", "query_string": urlencode(values).encode(), "headers": []})


def test_search_trims_and_escapes_like_metacharacters():
    assert search_term(request_with_query(q="  %_\\  ")) == "%_\\"
    assert like_pattern("%_\\") == "%\\%\\_\\\\%"
    with pytest.raises(HTTPException) as error:
        search_term(request_with_query(q="a" * 101))
    assert error.value.status_code == 422


def test_pagination_limits_are_enforced():
    assert page_values(request_with_query()) == (1, 20)
    assert page_values(request_with_query(page="3", size="50")) == (3, 50)
    for values in ({"page": "0"}, {"page": "abc"}, {"size": "51"}, {"size": "0"}):
        with pytest.raises(HTTPException) as error:
            page_values(request_with_query(**values))
        assert error.value.status_code == 422


def test_relationship_tables_enforce_unique_pairs_and_self_follow_check():
    for model, columns in ((DeveloperFollow, {"follower_id", "following_id"}), (ProjectLike, {"user_id", "project_id"}), (ProjectBookmark, {"user_id", "project_id"})):
        constraints = [item for item in model.__table__.constraints if isinstance(item, UniqueConstraint)]
        assert any({column.name for column in item.columns} == columns for item in constraints)
    assert any(isinstance(item, CheckConstraint) and "follower_id <> following_id" in str(item.sqltext) for item in DeveloperFollow.__table__.constraints)
