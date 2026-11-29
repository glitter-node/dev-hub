from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from app.core.communication import bounded_text, require_feature
from app.core.models import utcnow
from app.core.security import limit_request, require_csrf
from app.core.security_headers import MAIN_CSP


@pytest.mark.parametrize("value,maximum", [("", 10), ("  ", 10), ("longer than ten", 10), ("ab\x00cd", 10)])
def test_untrusted_text_is_rejected(value, maximum):
    with pytest.raises(HTTPException) as error:
        bounded_text(value, maximum)
    assert error.value.status_code == 422


def test_gate_rejects_disabled_subfeature():
    with pytest.raises(HTTPException) as error:
        require_feature(SimpleNamespace(communication_enabled=True, direct_messages_enabled=False), "direct_messages_enabled")
    assert error.value.status_code == 404


def test_csrf_rejects_missing_cookie():
    settings = SimpleNamespace(secret_key=SecretStr("x" * 32), session_cookie_name="session")
    request = SimpleNamespace(cookies={}, app=SimpleNamespace(state=SimpleNamespace(settings=settings)))
    with pytest.raises(HTTPException) as error:
        require_csrf(request, {"csrf_token": "invalid"})
    assert error.value.status_code == 400


def test_shared_rate_limit_returns_retry_after():
    row = SimpleNamespace(window_start=utcnow(), count=10)
    db = SimpleNamespace(execute=lambda *_: None, get=lambda *_, **__: row)
    with pytest.raises(HTTPException) as error:
        limit_request(db, "communication:comment:7", 10, 60)
    assert error.value.status_code == 429
    assert int(error.value.headers["Retry-After"]) > 0


def test_strict_csp_keeps_same_origin_connection_and_form_boundaries():
    assert "connect-src 'self'" in MAIN_CSP
    assert "form-action 'self'" in MAIN_CSP
    assert "unsafe-inline" not in MAIN_CSP
