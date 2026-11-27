import base64
import hashlib
from app.core.security_headers import MAIN_CSP, docs_csp
from app.core.security_headers import apply_security_headers
from app.core.config import Settings
from starlette.datastructures import MutableHeaders

def test_main_csp_has_no_inline_or_external_sources():
    assert MAIN_CSP.startswith("default-src 'none'")
    assert "child-src 'none'" in MAIN_CSP
    assert "unsafe-inline" not in MAIN_CSP
    assert "unsafe-eval" not in MAIN_CSP
    assert "https:" not in MAIN_CSP

def test_docs_csp_hashes_exact_inline_script_once():
    source = "\n  window.example = 1;\n"
    expected = "'sha256-" + base64.b64encode(hashlib.sha256(source.encode()).digest()).decode() + "'"
    html = "<script>" + source + "</script><script src='/static/app.js'></script><script>" + source + "</script><script type='application/json'>{}</script>"
    policy = docs_csp(html)
    assert expected in policy
    assert policy.count(expected) == 2
    assert "unsafe-inline" not in policy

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

def test_document_policy_is_limited_to_document_html():
    document_policy = docs_csp("<script>window.docs = true;</script>")
    document_headers = MutableHeaders(raw=[])
    apply_security_headers(document_headers, "/docs", Settings(), "https", document_policy)
    assert document_headers["content-security-policy"] == document_policy + "; upgrade-insecure-requests"
    error_headers = MutableHeaders(raw=[])
    apply_security_headers(error_headers, "/docs", Settings(), "https")
    assert error_headers["content-security-policy"] == MAIN_CSP + "; upgrade-insecure-requests"
