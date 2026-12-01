from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient
from app.main import create_app
from app.core.config import Settings
from app.core.web import CATALOG, utc_iso
from app.core.theme import stored_theme_hue
from sqlalchemy import create_engine
import app.main as main_module
import re

def form_token(html):
    return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

def test_csrf_rejects_missing_token(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    with TestClient(create_app(Settings(allowed_hosts=["testserver"]))) as client:
        assert client.post("/login", data={"identity": "someone", "password": "wrong"}).status_code == 400

def test_registration_stays_closed_without_published_policies(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    settings = Settings(allowed_hosts=["testserver"], registration_enabled=True)
    with TestClient(create_app(settings)) as client:
        assert client.post("/register").status_code == 503

def test_theme_choice_sets_cookie(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    with TestClient(create_app(Settings(allowed_hosts=["testserver"])), follow_redirects=False) as client:
        token = form_token(client.get("/").text)
        response = client.post("/theme/dark", data={"csrf_token": token})
        assert response.status_code == 303
        assert response.cookies.get("devhub_theme") == "dark"
        assert client.post("/theme/light", data={"csrf_token": "invalid"}).status_code == 400

def test_adaptive_hue_uses_existing_preference_and_static_palette(monkeypatch):
    assert stored_theme_hue(0) == 0
    assert stored_theme_hue("360") == 0
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    with TestClient(create_app(Settings(allowed_hosts=["testserver"])), follow_redirects=False) as client:
        token = form_token(client.get("/").text)
        for value in ("0", "135", "280", "360"):
            response = client.post("/theme/hue", data={"csrf_token": token, "hue": value})
            assert response.status_code == 303
            assert response.cookies.get("devhub_hue") == str(int(value) % 360)
            assert f'data-theme-hue="{int(value) % 360}"' in client.get("/").text
        stylesheet = client.get("/static/css/theme-hue.css").text
        for hue in (0, 20, 75, 95, 135, 175, 200, 250, 275, 280, 350, 359):
            assert f':root[data-theme-hue="{hue}"]' in stylesheet
        for token in ("--color-bg", "--color-surface", "--color-input-bg", "--color-border-strong", "--color-table-header"):
            assert token in stylesheet
        assert "--hue-light-canvas:" in stylesheet
        assert "--hue-dark-canvas:" in stylesheet
        assert "--color-bg:var(--hue-light-canvas)" in stylesheet
        assert "--color-bg:var(--hue-dark-canvas)" in stylesheet
        assert "--color-input-border:var(--hue-dark-strong)" in stylesheet
        assert "--color-danger-foreground:#101622" in stylesheet
        response = client.post("/theme/hue", data={"csrf_token": token, "hue": "default"})
        assert response.status_code == 303
        assert 'data-theme-hue=' not in client.get("/").text

def test_csrf_token_is_signed_and_state_changes_require_post(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    with TestClient(create_app(Settings(allowed_hosts=["testserver"])), follow_redirects=False) as client:
        page = client.get("/")
        token = form_token(page.text)
        assert token != client.cookies.get("devhub_csrf")
        client.get("/theme/dark")
        assert client.cookies.get("devhub_theme") is None
        assert client.post("/theme/dark", data={"csrf_token": token}, headers={"Origin": "https://evil.example"}).status_code == 400
        assert client.post("/theme/dark", data={"csrf_token": token}).status_code == 303

def test_public_routes(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    settings = Settings(allowed_hosts=["testserver"])
    with TestClient(create_app(settings), base_url="https://testserver") as client:
        for path in ["/", "/healthz", "/robots.txt", "/sitemap.xml", "/favicon.ico", "/static/css/app.css"]:
            assert client.get(path).status_code == 200
        assert client.get("/docs").status_code == 404
        assert "unsafe-inline" not in client.get("/").headers["content-security-policy"]
        assert client.get("/").headers["content-security-policy"].startswith("default-src 'none'")
        assert client.get("/").headers["cross-origin-opener-policy"] == "same-origin"
        token = form_token(client.get("/").text)
        assert client.post("/locale/en", data={"csrf_token": token}).status_code == 200
        assert "Discover what members build" in client.get("/").text

def test_host_validation(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    with TestClient(create_app(Settings(allowed_hosts=["testserver"]))) as client:
        assert client.get("/", headers={"host":"invalid.example"}).status_code == 400


def test_readiness(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    with TestClient(create_app(Settings(allowed_hosts=["testserver"]))) as client:
        assert client.get("/readyz").json() == {"status": "ready"}

def test_documentation_disabled_and_oauth_redirect_absent(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    with TestClient(create_app(Settings(allowed_hosts=["testserver"]))) as client:
        for path in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
            assert client.get(path).status_code == 404

def test_public_documentation_uses_same_origin_schema(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    settings = Settings(allowed_hosts=["testserver"], api_docs_enabled=True, api_openapi_enabled=True, api_redoc_enabled=True, api_docs_access="public")
    with TestClient(create_app(settings), follow_redirects=False) as client:
        docs = client.get("/docs")
        assert docs.status_code == 303
        assert docs.headers["location"] == "/openapi.json"
        assert docs.headers["content-security-policy"].startswith("default-src 'none'")
        assert "https://" not in docs.headers["content-security-policy"]
        assert client.get("/openapi.json").status_code == 200
        redoc = client.get("/redoc")
        assert redoc.status_code == 303
        assert redoc.headers["location"] == "/openapi.json"

def test_admin_documentation_requires_login(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    settings = Settings(allowed_hosts=["testserver"], api_docs_enabled=True, api_openapi_enabled=True, api_docs_access="admin")
    with TestClient(create_app(settings), follow_redirects=False) as client:
        assert client.get("/docs").status_code == 303
        assert client.get("/openapi.json").status_code == 401

def test_utc_iso_normalizes_stored_and_aware_datetimes():
    stored = datetime(2026, 11, 27, 14, 12, 26)
    local = datetime(2026, 11, 27, 23, 12, 26, tzinfo=timezone(timedelta(hours=9)))
    assert utc_iso(stored) == "2026-11-27T14:12:26Z"
    assert utc_iso(local) == "2026-11-27T14:12:26Z"
    assert utc_iso(None) is None

def test_ui_localization_keys_match_across_supported_languages():
    expected = set(CATALOG["en"])
    assert all(set(words) == expected for words in CATALOG.values())
    assert CATALOG["ko"]["audit_occurred_at"] == "발생 시간"
    assert CATALOG["ko"]["revoke_session"] == "세션 종료"
