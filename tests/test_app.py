from fastapi.testclient import TestClient
from app.main import create_app
from app.core.config import Settings
from sqlalchemy import create_engine
import app.main as main_module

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
        response = client.get("/theme/dark")
        assert response.status_code == 303
        assert response.cookies.get("devhub_theme") == "dark"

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
        assert client.get("/locale/en").status_code == 200
        assert "Discover what developers build" in client.get("/").text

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

def test_public_documentation_uses_scoped_csp(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    settings = Settings(allowed_hosts=["testserver"], api_docs_enabled=True, api_openapi_enabled=True, api_redoc_enabled=True, api_docs_access="public")
    with TestClient(create_app(settings)) as client:
        docs = client.get("/docs")
        assert docs.status_code == 200
        assert "'sha256-" in docs.headers["content-security-policy"]
        assert "https://cdn.jsdelivr.net" in docs.headers["content-security-policy"]
        assert "https://cdn.jsdelivr.net" not in client.get("/").headers["content-security-policy"]
        assert client.get("/openapi.json").status_code == 200
        assert client.get("/redoc").status_code == 200

def test_admin_documentation_requires_login(monkeypatch):
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    settings = Settings(allowed_hosts=["testserver"], api_docs_enabled=True, api_openapi_enabled=True, api_docs_access="admin")
    with TestClient(create_app(settings), follow_redirects=False) as client:
        assert client.get("/docs").status_code == 303
        assert client.get("/openapi.json").status_code == 401
