import html
import re
from urllib.parse import urlsplit

from fastapi import HTTPException
from sqlalchemy import select

from app.core.collaboration import can_view_project, delegated, public_filter
from app.core.models import Project, Release, User

VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?\Z")
LINK = re.compile(r"\[([^\]\n]{1,160})\]\((https://[^\s)]+)\)")
CATEGORIES = {"added", "changed", "deprecated", "removed", "fixed", "security"}
TYPES = {"stable", "pre_release", "beta", "release_candidate"}


def normalize_version(value):
    value = str(value or "").strip()
    if value.startswith("v"):
        value = value[1:]
    match = VERSION.fullmatch(value) if len(value) <= 200 else None
    if match is None or any(part.isdigit() and len(part) > 1 and part.startswith("0") for part in (match.group(4) or "").split(".")):
        raise HTTPException(422, "release_invalid_version")
    return value


def version_key(value):
    match = VERSION.fullmatch(value)
    major, minor, patch = (int(match.group(index)) for index in (1, 2, 3))
    prerelease = match.group(4)
    identifiers = tuple((0, int(part)) if part.isdigit() else (1, part) for part in prerelease.split(".")) if prerelease else ()
    return major, minor, patch, bool(prerelease is None), identifiers


def release_type_for(version):
    prerelease = VERSION.fullmatch(version).group(4)
    if prerelease is None:
        return "stable"
    first = prerelease.split(".")[0].lower()
    return "beta" if first == "beta" else "release_candidate" if first == "rc" else "pre_release"


def validate_type(version, kind):
    if kind not in TYPES or release_type_for(version) != kind:
        raise HTTPException(422, "release_invalid_type")


def latest_releases(items):
    stable = None
    prerelease = None
    for item in items:
        if item.release_type == "stable":
            if stable is None or version_key(item.version) > version_key(stable.version):
                stable = item
        elif prerelease is None or version_key(item.version) > version_key(prerelease.version):
            prerelease = item
    return stable, prerelease


def public_release_query():
    return select(Release).join(Project, Project.id == Release.project_id).join(User, User.id == Project.owner_id).where(Release.status.in_(("published", "archived")), Release.visibility == "public", Release.restricted.is_(False), public_filter())


def may_view(release, project, viewer, is_admin=False, db=None, settings=None):
    if project is None or release is None or release.project_id != project.id:
        return False
    if is_admin:
        return True
    user_id = getattr(viewer, "id", None)
    if db is None:
        raise ValueError("Database authorization context required")
    if delegated(db, settings, project, user_id, "release_manager"):
        return True
    visible = can_view_project(db, settings, project, user_id)
    return visible and release.visibility == "public" and release.status in {"published", "archived"} and not release.restricted


def external_url(value):
    value = str(value or "").strip()
    if len(value) > 1000 or any(char.isspace() or ord(char) < 33 or char == "\\" for char in value):
        raise HTTPException(422, "release_invalid_url")
    try:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or not parsed.netloc or parsed.port == 0:
            raise ValueError("Invalid HTTPS URL")
    except ValueError as exc:
        raise HTTPException(422, "release_invalid_url") from exc
    return value


def inline_text(value):
    return re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", html.escape(value))


def inline_notes(value):
    output = []
    cursor = 0
    for match in LINK.finditer(value):
        output.append(inline_text(value[cursor:match.start()]))
        try:
            url = external_url(match.group(2))
        except HTTPException:
            output.append(inline_text(match.group(0)))
        else:
            output.append(f'<a href="{html.escape(url, quote=True)}" rel="noopener noreferrer" target="_blank">{inline_text(match.group(1))}</a>')
        cursor = match.end()
    output.append(inline_text(value[cursor:]))
    return "".join(output)


def render_notes(value):
    lines = []
    for raw in str(value or "").splitlines():
        if raw.startswith("### "):
            lines.append(f"<h3>{inline_notes(raw[4:])}</h3>")
        elif raw.startswith("## "):
            lines.append(f"<h2>{inline_notes(raw[3:])}</h2>")
        elif raw.startswith("# "):
            lines.append(f"<h2>{inline_notes(raw[2:])}</h2>")
        elif raw.startswith("- "):
            lines.append(f'<p class="release-bullet">• {inline_notes(raw[2:])}</p>')
        elif raw:
            lines.append(f"<p>{inline_notes(raw)}</p>")
    return "\n".join(lines)
