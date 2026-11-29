import json
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.core.models import DeveloperProfile, User, Role, Permission, UserRole, RolePermission
from app.core.security import csrf_token, get_session
from app.core.theme import DEFAULT_THEME_HUE, stored_theme_hue

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"ko": "한국어", "en": "English", "ja": "日本語", "zh-CN": "简体中文"}
CATALOG = {code: {**json.loads((ROOT / "lang" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "developer_project" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "discovery_social" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "release_management" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_controls" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_comments" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_messages" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_notifications" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_settings" / f"{code}.json").read_text(encoding="utf-8"))} for code in LANGUAGES}

def utc_iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    aware = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    return aware.isoformat(timespec="seconds").replace("+00:00", "Z")

def format_bytes(value: int | None) -> str:
    amount = max(0, int(value or 0))
    if amount == 0:
        return "0 B"
    if amount < 1024:
        return f"{amount} B"
    if amount < 104857.6:
        return f"{amount / 1024:.1f} KiB"
    return f"{amount / 1048576:.1f} MiB"

def locale_for(request, settings, user=None):
    candidates = [request.query_params.get("lang"), user.profile.locale if user and user.profile else None, request.cookies.get("devhub_locale")]
    preferences = []
    for item in request.headers.get("accept-language", "").split(","):
        code, _, quality = item.strip().partition(";q=")
        try:
            weight = float(quality) if quality else 1.0
        except ValueError:
            continue
        if 0 < weight <= 1:
            preferences.append((weight, code))
    for _, code in sorted(preferences, key=lambda item: -item[0]):
        normalized = next((supported for supported in LANGUAGES if supported.lower() == code.lower()), None)
        candidates.append(normalized or code.split("-")[0])
    candidates.append(settings.app_locale)
    return next((code for code in candidates if code in LANGUAGES and code in settings.app_supported_locales), "ko")

def current_user(request, db, settings):
    session = get_session(db, request.cookies.get(settings.session_cookie_name))
    if not session:
        return None, None
    user = db.scalar(select(User).options(selectinload(User.profile)).where(User.id == session.user_id))
    return (user, session) if user and user.status == "active" else (None, None)

def has_permission(db, user_id, permission):
    query = select(Permission.id).join(RolePermission).join(Role).join(UserRole).where(UserRole.user_id == user_id, Permission.name == permission)
    return db.scalar(query) is not None

def render(templates, request, settings, db, name, extra=None, status_code=200):
    user, session = current_user(request, db, settings)
    locale = locale_for(request, settings, user)
    words = CATALOG[locale]
    nonce, token = csrf_token(request)
    saved_hue = user.profile.theme_hue if user and user.profile else request.cookies.get("devhub_hue")
    theme_hue = stored_theme_hue(saved_hue)
    developer = db.get(DeveloperProfile, user.id) if user else None
    context = {"settings": settings, "words": words, "locale": locale, "languages": LANGUAGES, "user": user, "session": session, "developer": developer, "avatar_media_id": developer.avatar_media_id if developer else None, "admin": bool(user and has_permission(db, user.id, "admin.access")), "csrf_token": token, "meta_description": words.get("meta_description", ""), "utc_iso": utc_iso, "format_bytes": format_bytes, "theme_hue": theme_hue, "default_theme_hue": DEFAULT_THEME_HUE}
    context.update(extra or {})
    response = templates.TemplateResponse(request=request, name=name, context=context, status_code=status_code)
    response.headers["Cache-Control"] = "private, no-store"
    if request.cookies.get("devhub_csrf") != nonce:
        response.set_cookie("devhub_csrf", nonce, secure=settings.app_env == "production", httponly=True, samesite="lax", path="/")
    if user:
        if theme_hue is None and "devhub_hue" in request.cookies:
            response.delete_cookie("devhub_hue", path="/")
        elif theme_hue is not None and request.cookies.get("devhub_hue") != str(theme_hue):
            response.set_cookie("devhub_hue", str(theme_hue), secure=settings.app_env == "production", httponly=True, samesite="lax", path="/", max_age=31536000)
    elif "devhub_hue" in request.cookies and theme_hue is None:
        response.delete_cookie("devhub_hue", path="/")
    db.commit()
    return response
