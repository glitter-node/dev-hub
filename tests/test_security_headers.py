from app.core.security_headers import MAIN_CSP
from app.core.security_headers import apply_security_headers
from app.core.config import Settings
from starlette.datastructures import MutableHeaders

def test_main_csp_has_no_inline_or_external_sources():
    assert MAIN_CSP.startswith("default-src 'none'")
    assert "child-src 'none'" in MAIN_CSP
    assert "unsafe-inline" not in MAIN_CSP
    assert "unsafe-eval" not in MAIN_CSP
    assert "https:" not in MAIN_CSP

def test_main_headers_replace_untrusted_policy():
    headers = MutableHeaders(raw=[(b"content-security-policy", b"default-src *")])
    apply_security_headers(headers, "/favicon.ico", Settings(), "https")
    assert headers["content-security-policy"] == MAIN_CSP + "; upgrade-insecure-requests"
    assert headers["cross-origin-opener-policy"] == "same-origin"
    assert headers["permissions-policy"].endswith("payment=()")
    assert headers["strict-transport-security"].startswith("max-age=")

def test_http_main_policy_does_not_upgrade():
    headers = MutableHeaders(raw=[])
    apply_security_headers(headers, "/", Settings(), "http")
    assert headers["content-security-policy"] == MAIN_CSP

def test_document_path_uses_main_policy():
    document_headers = MutableHeaders(raw=[])
    apply_security_headers(document_headers, "/docs", Settings(), "https")
    assert document_headers["content-security-policy"] == MAIN_CSP + "; upgrade-insecure-requests"
    error_headers = MutableHeaders(raw=[])
    apply_security_headers(error_headers, "/docs", Settings(), "https")
    assert error_headers["content-security-policy"] == MAIN_CSP + "; upgrade-insecure-requests"
