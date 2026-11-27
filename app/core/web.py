import json
from pathlib import Path
from fastapi import HTTPException
from sqlalchemy import select
from app.core.models import User, Role, Permission, UserRole, RolePermission
from app.core.security import csrf_token, get_session

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"ko": "한국어", "en": "English", "ja": "日本語", "zh-CN": "简体中文"}
CATALOG = {code: json.loads((ROOT / "lang" / f"{code}.json").read_text(encoding="utf-8")) for code in LANGUAGES}

def locale_for(request, settings, user=None):
    candidates = [request.query_params.get("lang"), user.profile.locale if user and user.profile else None, request.cookies.get("devhub_locale")]
    candidates += [part.split(";")[0].strip() for part in request.headers.get("accept-language", "").split(",")]
    candidates.append(settings.app_locale)
    return next((code for code in candidates if code in LANGUAGES and code in settings.app_supported_locales), "ko")

def current_user(request, db, settings):
    session = get_session(db, request.cookies.get(settings.session_cookie_name))
    if not session:
        return None, None
    user = db.get(User, session.user_id)
    return (user, session) if user and user.status == "active" else (None, None)

def has_permission(db, user_id, permission):
    query = select(Permission.id).join(RolePermission).join(Role).join(UserRole).where(UserRole.user_id == user_id, Permission.name == permission)
    return db.scalar(query) is not None

def render(templates, request, settings, db, name, extra=None, status_code=200):
    user, session = current_user(request, db, settings)
    locale = locale_for(request, settings, user)
    words = CATALOG[locale]
    context = {"settings": settings, "words": words, "locale": locale, "languages": LANGUAGES, "user": user, "session": session, "admin": bool(user and has_permission(db, user.id, "admin.access")), "csrf_token": csrf_token(request), "meta_description": words.get("meta_description", "")}
    context.update(extra or {})
    response = templates.TemplateResponse(request=request, name=name, context=context, status_code=status_code)
    if not request.cookies.get("devhub_csrf"):
        response.set_cookie("devhub_csrf", context["csrf_token"], secure=settings.app_env == "production", httponly=True, samesite="lax", path="/")
    db.commit()
    return response
