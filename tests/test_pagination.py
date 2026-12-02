from types import SimpleNamespace
from urllib.parse import quote

import pytest
from fastapi import HTTPException
from starlette.datastructures import QueryParams

from app.core.pagination import query_integer
from app.modules.discovery_social import page_values


def request(query):
    return SimpleNamespace(query_params=QueryParams(query))


@pytest.mark.parametrize("raw", ["", "abc", "-1", "0", "1.5", " 1", "+1", "١", "１", "9" * 33])
def test_invalid_page_preserves_route_response_policy(raw):
    query = f"page={quote(raw, safe='')}"
    assert query_integer(request(query), "page", default=1, maximum=10000) == 1
    with pytest.raises(HTTPException) as error:
        page_values(request(query))
    assert error.value.status_code == 422
    assert error.value.detail == "invalid_input"


def test_limits_and_duplicate_parameters():
    assert query_integer(request("page=10001"), "page", default=1, maximum=10000) == 10000
    assert query_integer(request("page=2&page=3"), "page", default=1, maximum=10000) == 3
    assert query_integer(request("page=3&page=bad"), "page", default=1, maximum=10000) == 1
    assert query_integer(request("page=bad&page=3"), "page", default=1, maximum=10000) == 3
    assert query_integer(request("page=0002"), "page", default=1, maximum=10000) == 2
    assert query_integer(request("page=999999"), "page", default=1, maximum=10000, max_digits=6) == 10000
    assert query_integer(request("page=1000000"), "page", default=1, maximum=10000, max_digits=6) == 1
    assert query_integer(request("page=99999999"), "page", default=1, maximum=10000, max_digits=8) == 10000
    assert query_integer(request("page=100000000"), "page", default=1, maximum=10000, max_digits=8) == 1
    assert page_values(request("page=10000&size=50")) == (10000, 50)
    assert page_values(request("page=1&page=2&size=20&size=50")) == (2, 50)
    for query in ("page=10001", "page=1&page=bad", "size=51", "size=20&size=bad"):
        with pytest.raises(HTTPException) as error:
            page_values(request(query))
        assert error.value.status_code == 422
