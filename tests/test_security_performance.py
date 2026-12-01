from types import SimpleNamespace


from app.core.http_limits import body_limit
from app.core.observability import RequestMetrics
from app.core.security import identity_limit_key, new_token, session_filter, verify_password, DUMMY_PASSWORD_HASH


def test_request_body_limits_follow_existing_upload_policy():
    settings = SimpleNamespace(request_body_max_bytes=2097152, media_avatar_max_bytes=5242880, media_cover_max_bytes=10485760, media_gallery_max_bytes=10485760, release_asset_max_bytes=26214400)
    assert body_limit(settings, "/login") == 2097152
    assert body_limit(settings, "/dashboard/profile/avatar") == 7340032
    assert body_limit(settings, "/dashboard/projects/3/images") == 12582912
    assert body_limit(settings, "/dashboard/projects/3/releases/4/assets/upload") == 28311552
    assert body_limit(settings, "/dashboard/projects/3/releases/4/assets/upload/other") == 2097152


def test_session_tokens_and_invalid_hashes():
    assert session_filter(new_token()) is not None
    assert session_filter("invalid") is None
    assert session_filter("x" * 10000) is None
    assert not verify_password("wrong", DUMMY_PASSWORD_HASH)
    assert not verify_password("wrong", "invalid")
    assert not verify_password("x" * 1025, DUMMY_PASSWORD_HASH)


def test_identity_limit_keys_are_scoped():
    secret = SimpleNamespace(get_secret_value=lambda: "x" * 64)
    settings = SimpleNamespace(secret_key=secret)
    first = identity_limit_key(settings, "login", "example@example.org")
    assert "example@example.org" not in first
    assert first == identity_limit_key(settings, "login", "example@example.org")
    assert first != identity_limit_key(settings, "reset", "example@example.org")


def test_worker_metrics_are_aggregate_and_bounded():
    metrics = RequestMetrics()
    metrics.enter()
    assert metrics.snapshot()["active"] == 1
    metrics.leave(200, 42)
    metrics.enter()
    metrics.leave(503, 6000)
    result = metrics.snapshot()
    assert result["active"] == 0
    assert result["total"] == 2
    assert result["statuses"] == {"2xx": 1, "5xx": 1}
    assert result["latency"]["50"] == 1
    assert result["latency"]["over"] == 1


def test_local_redirects_and_safe_notes():
    from app.core.security import local_redirect
    from app.core.releases import render_notes

    assert local_redirect("/projects?q=hello") == "/projects?q=hello"
    for value in ("https://example.org", "//example.org", "/%2Fexample.org", "/%5Cexample.org", "/\n/path"):
        assert local_redirect(value) == "/"
    notes = render_notes("[safe](https://example.org/?a=1&b=2)\n[x](https://user@example.org)\n<script>alert(1)</script>")
    assert 'href="https://example.org/?a=1&amp;b=2"' in notes
    assert 'href="https://user@example.org"' not in notes
    assert "<script>" not in notes
