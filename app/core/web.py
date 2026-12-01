import json
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from app.core.models import DeveloperProfile, User, Role, Permission, UserRole, RolePermission, UserSession
from app.core.security import csrf_token, session_filter, mark_session_activity
from app.core.theme import DEFAULT_THEME_HUE, stored_theme_hue
from app.core.public_beta import published_policies, registration_available

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"ko": "한국어", "en": "English", "ja": "日本語", "zh-CN": "简体中文"}
CATALOG = {code: {**json.loads((ROOT / "lang" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "developer_project" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "discovery_social" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "release_management" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_controls" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_comments" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_messages" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_notifications" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "communication_settings" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "collaboration" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "moderation" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "security_operations" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "public_beta" / f"{code}.json").read_text(encoding="utf-8")), **json.loads((ROOT / "lang" / "production" / f"{code}.json").read_text(encoding="utf-8"))} for code in LANGUAGES}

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
    conditions = session_filter(request.cookies.get(settings.session_cookie_name))
    if conditions is None:
        return None, None
    row = db.execute(select(User, UserSession).join(UserSession, UserSession.user_id == User.id).options(joinedload(User.profile)).where(*conditions, User.status == "active")).one_or_none()
    if row is None:
        return None, None
    user, session = row
    return user, session

def has_permission(db, user_id, permission):
    query = select(Permission.id).join(RolePermission).join(Role).join(UserRole).where(UserRole.user_id == user_id, Permission.name == permission)
    return db.scalar(query) is not None

def permission_names(db, user_id):
    return set(db.scalars(select(Permission.name).join(RolePermission, RolePermission.permission_id == Permission.id).join(UserRole, UserRole.role_id == RolePermission.role_id).where(UserRole.user_id == user_id)))

def render(templates, request, settings, db, name, extra=None, status_code=200):
    user, session = current_user(request, db, settings)
    if session is not None:
        mark_session_activity(session, settings.session_activity_interval_seconds)
    locale = locale_for(request, settings, user)
    words = CATALOG[locale]
    if settings.production_enabled:
        words = {**words, **{key.removeprefix("production_label_"): value for key, value in words.items() if key.startswith("production_label_")}}
    nonce, token = csrf_token(request)
    saved_hue = user.profile.theme_hue if user and user.profile else request.cookies.get("devhub_hue")
    theme_hue = stored_theme_hue(saved_hue)
    developer = db.get(DeveloperProfile, user.id) if user else None
    permissions = permission_names(db, user.id) if user else set()
    context = {"settings": settings, "words": words, "locale": locale, "languages": LANGUAGES, "user": user, "session": session, "developer": developer, "avatar_media_id": developer.avatar_media_id if developer else None, "admin": "admin.access" in permissions, "csrf_token": token, "meta_description": words.get("meta_description", ""), "utc_iso": utc_iso, "format_bytes": format_bytes, "theme_hue": theme_hue, "default_theme_hue": DEFAULT_THEME_HUE}
    context.update(extra or {})
    context["beta_registration_available"] = registration_available(settings)
    if settings.service_policies_enabled:
        context["beta_policies"] = published_policies(settings)
    context["report_operator"] = "moderation.read" in permissions
    context["moderation_staff"] = bool(settings.moderation_enabled and context["report_operator"])
    context["moderation_enforcer"] = bool(settings.moderation_enabled and "moderation.enforce" in permissions)
    context["release_operator"] = bool(context["admin"] and "release.manage" in permissions)
    context["security_operator"] = {"admin.access", "audit.read"}.issubset(permissions)
    context["beta_operator"] = {"admin.access", "beta.feedback.read"}.issubset(permissions)
    context["beta_manager"] = context["beta_operator"] and "beta.feedback.manage" in permissions
    context["privacy_operator"] = {"admin.access", "privacy.requests.read"}.issubset(permissions)
    context["privacy_manager"] = context["privacy_operator"] and "privacy.requests.manage" in permissions
    context["service_notice"] = getattr(request.app.state, "service_notice", None)
    project = context.get("project")
    if project is not None:
        from app.core.collaboration import capabilities, ownership, personal_owner
        from app.core.models import Organization
        from app.core.collaboration import organization_role
        context["project_permissions"] = capabilities(db, settings, project, user.id) if user else set()
        link = ownership(db, project)
        org = db.get(Organization, link.organization_id) if link else None
        context["project_organization"] = org if org and (org.visibility == "public" and not org.moderation_restricted or organization_role(db,org,user.id if user else None)) else None
        context["organization_owned"] = bool(link)
        context["personal_owner"] = db.get(User, personal_owner(project)) if not link else None

    from app.core.models import Organization, OrganizationProject, Project
    list_ids = {item.id for key in ("projects","latest_projects","popular_projects","recent_projects") for item in context.get(key,[]) if isinstance(item,Project)}
    if list_ids:
        rows = db.execute(select(OrganizationProject.project_id,Organization.name,Organization.visibility,Organization.moderation_restricted).join(Organization,Organization.id==OrganizationProject.organization_id).where(OrganizationProject.project_id.in_(list_ids),OrganizationProject.owned.is_(True))).all()
        context["organization_labels"] = {pid: name if visibility == "public" and not restricted else words["collab_organization_owned"] for pid,name,visibility,restricted in rows}
        personal_rows = db.execute(select(Project.id,User.username).join(User,User.id==Project.personal_owner_id).where(Project.id.in_(list_ids),Project.personal_owner_id.is_not(None))).all()
        context["personal_owner_labels"] = dict(personal_rows)
    else:
        context["organization_labels"] = {}
        context["personal_owner_labels"] = {}
    response = templates.TemplateResponse(request=request, name=name, context=context, status_code=status_code)
    response.headers["Cache-Control"] = "private, no-store"
    if project is not None and (project.visibility != "public" or project.moderation_restricted):
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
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
