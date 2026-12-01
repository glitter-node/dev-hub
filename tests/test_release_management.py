from types import SimpleNamespace
from contextlib import contextmanager

import pytest
from fastapi import HTTPException
from sqlalchemy import UniqueConstraint
from starlette.routing import Match

from app.core.models import Release, User
from app.core.release_storage import validate_upload_name
from app.core.releases import external_url, latest_releases, may_view, normalize_version, release_type_for, render_notes, version_key
from app.modules import release_management


def test_release_post_routes_do_not_shadow_changelog():
    router = release_management.setup(None, None, None)

    def first_match(path):
        scope = {"type": "http", "method": "POST", "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)

    prefix = "/dashboard/projects/1/releases/2"
    assert first_match(f"{prefix}/changelog") == "add_change"
    assert first_match(f"{prefix}/publish") == "transition"
    assert first_match(f"{prefix}/unknown") is None


@pytest.mark.parametrize("raw,normalized", [("v1.0.0", "1.0.0"), ("0.1.0", "0.1.0"), ("1.0.0-alpha.1", "1.0.0-alpha.1"), ("1.0.0-beta.1+build.1", "1.0.0-beta.1+build.1")])
def test_normalize_valid_versions(raw, normalized):
    assert normalize_version(raw) == normalized


@pytest.mark.parametrize("raw", ["1.0", "01.0.0", "1.0.0-alpha.01", "1.0.0-", "1.0.0+", "1.0.0-α"])
def test_reject_invalid_versions(raw):
    with pytest.raises(HTTPException):
        normalize_version(raw)


def test_semantic_precedence_and_latest_groups():
    assert version_key("1.0.0-alpha.2") < version_key("1.0.0-alpha.10") < version_key("1.0.0")
    assert version_key("1.0.0+one") == version_key("1.0.0+two")
    items = [SimpleNamespace(version="2.0.0-beta.1", release_type="beta"), SimpleNamespace(version="1.9.0", release_type="stable")]
    stable, prerelease = latest_releases(items)
    assert stable.version == "1.9.0"
    assert prerelease.version == "2.0.0-beta.1"
    assert latest_releases(items[:1])[0] is None
    assert release_type_for("1.0.0-rc.1") == "release_candidate"


def test_markdown_escapes_active_content_and_links():
    rendered = render_notes("# Title\n<script>alert(1)</script>\n[x](javascript:alert(1))\n[safe](https://example.com/file)")
    assert "<script>" not in rendered
    assert "href=\"javascript:" not in rendered
    assert 'href="https://example.com/file"' in rendered


def test_external_url_rejects_credentials_and_unsafe_schemes():
    assert external_url("https://example.com/download") == "https://example.com/download"
    for value in ("http://example.com", "https://user:pass@example.com", "javascript:alert(1)"):
        with pytest.raises(HTTPException):
            external_url(value)


def test_project_version_unique_and_visibility_inheritance():
    assert any({column.name for column in item.columns} == {"project_id", "version"} for item in Release.__table__.constraints if isinstance(item, UniqueConstraint))
    owner = SimpleNamespace(id=7)
    viewer = SimpleNamespace(id=8)
    project = SimpleNamespace(id=5, owner_id=7, personal_owner_id=None, visibility="private", moderation_restricted=False, owner=SimpleNamespace(status="active"))
    db = SimpleNamespace(get=lambda model, key, **kwargs: SimpleNamespace(status="active") if model is User else None)
    settings = SimpleNamespace(collaboration_enabled=False)
    release = SimpleNamespace(project_id=5, status="published", visibility="public", restricted=False)
    assert may_view(release, project, owner, db=db, settings=settings)
    assert not may_view(release, project, viewer, db=db, settings=settings)
    project.visibility = "public"
    assert may_view(release, project, viewer, db=db, settings=settings)
    release.restricted = True
    assert not may_view(release, project, viewer, db=db, settings=settings)


def test_upload_name_and_declared_type_policy():
    settings = SimpleNamespace(release_allowed_extensions=[".zip", ".pdf"], release_allowed_media_types=["application/zip", "application/pdf"])
    assert validate_upload_name("release.zip", "application/zip", settings) == ("release.zip", ".zip")
    for name, mime in (("../release.zip", "application/zip"), ("release.html", "text/html"), ("release.zip", "text/plain")):
        with pytest.raises(HTTPException):
            validate_upload_name(name, mime, settings)


def test_cleanup_keeps_a_still_referenced_file(monkeypatch):
    calls = []

    class Session:
        def __init__(self):
            self.rows = iter((object(), 12))

        def scalar(self, statement):
            return next(self.rows)

    class Factory:
        @contextmanager
        def begin(self):
            yield Session()

    monkeypatch.setattr(release_management, "delete_file", lambda settings, key: calls.append(key))
    release_management.cleanup_keys(Factory(), object(), ["a" * 48])
    assert calls == []
