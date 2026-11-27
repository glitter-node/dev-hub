from fastapi.testclient import TestClient
from sqlalchemy import create_engine

import app.main as main_module
from app.core.config import Settings


def test_restricted_path_boundaries():
    assert main_module.is_restricted_resource("/favicon.ico")
    assert main_module.is_restricted_resource("/static/gimg/favicon")
    assert main_module.is_restricted_resource("/static/gimg/favicon/icon.png")
    assert not main_module.is_restricted_resource("/static/gimg/favicon-other/icon.png")
    assert not main_module.is_restricted_resource("/static/css/app.css")


def test_internal_ranges_do_not_depend_on_missing_shared_attribute(monkeypatch):
    monkeypatch.delattr(main_module.const, "INTERNAL_IP_RANGES", raising=False)
    assert main_module.is_internal_ip("127.0.0.1")
    assert main_module.is_internal_ip("10.11.12.10")
    assert not main_module.is_internal_ip("192.168.1.10")


def test_external_client_gets_local_uncached_404(monkeypatch, tmp_path):
    monkeypatch.setattr(main_module.const, "BLOCK_IP", [])
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    monkeypatch.setitem(main_module.const.TEMPLATES_CONTEXT, "fav_vdi", str(tmp_path))
    with TestClient(main_module.create_app(Settings(allowed_hosts=["testserver"])), client=("198.51.100.10", 50000), follow_redirects=False) as client:
        for path in ("/favicon.ico", "/favicon.svg", "/robots.txt", "/sitemap.xml", "/static/gimg/favicon/icon.png", "/static/gimg/favicon/devhub-site.webmanifest", "/static/missing.css"):
            response = client.get(path)
            assert response.status_code == 404
            assert response.headers["cache-control"] == "no-store"
            assert "location" not in response.headers
            assert "manifest-src 'self'" in response.headers["content-security-policy"]


def test_internal_client_can_read_shared_file(monkeypatch, tmp_path):
    monkeypatch.setattr(main_module.const, "BLOCK_IP", [])
    monkeypatch.setattr(main_module, "make_engine", lambda settings: create_engine("sqlite:///:memory:"))
    monkeypatch.setitem(main_module.const.TEMPLATES_CONTEXT, "fav_vdi", str(tmp_path))
    (tmp_path / "icon.png").write_bytes(b"sample")
    with TestClient(main_module.create_app(Settings(allowed_hosts=["testserver"])), client=("127.0.0.1", 50000)) as client:
        response = client.get("/static/gimg/favicon/icon.png")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "private, no-store"
