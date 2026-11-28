import re
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select, func, or_, update
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.core.models import AuditLog, User, UserSession, UserRole, RolePermission, Permission, EmailChangeToken, DeveloperFollow, DeveloperProfile, Project, ProjectBookmark, ProjectLike, MediaAsset, utcnow, Role
from app.core.security import hasher, require_csrf, revoke_sessions, verify_password, new_token, digest, limit_request
from app.core.web import LANGUAGES, current_user, has_permission, render
from app.modules.auth import send_mail


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def account_page(request, kind, extra=None):
        with factory() as db:
            user, session = current_user(request, db, settings)
            if user is None or session is None:
                return RedirectResponse("/login", 303)
            roles = db.scalars(select(Role.name).join(UserRole).where(UserRole.user_id == user.id)).all()
            context = {"kind": kind, "current_session_id": session.id, "account_roles": roles, **(extra or {})}
            if kind == "profile":
                context["developer"] = db.get(DeveloperProfile, user.id)
            if kind == "dashboard":
                developer = db.get(DeveloperProfile, user.id)
                counts = dict(db.execute(select(Project.visibility, func.count(Project.id)).where(Project.owner_id == user.id).group_by(Project.visibility)).all())
                completed = sum(bool(value) for value in (developer.headline if developer else None, user.profile.bio, developer.location if developer else None, developer.company if developer else None, user.profile.website_url, developer.avatar_media_id if developer else None))
                media_usage = db.scalar(select(func.coalesce(func.sum(MediaAsset.file_size), 0)).where(MediaAsset.owner_id == user.id)) or 0
                media_limit = max(1, settings.media_user_max_bytes)
                visible_developers = select(DeveloperProfile.user_id).join(User, User.id == DeveloperProfile.user_id).where(DeveloperProfile.visibility == "public", User.status == "active")
                visible_projects = select(Project.id).join(User, User.id == Project.owner_id).where(Project.visibility == "public", User.status == "active")
                social_counts = {"followers": db.scalar(select(func.count(DeveloperFollow.id)).where(DeveloperFollow.following_id == user.id, DeveloperFollow.follower_id.in_(visible_developers))) or 0, "following": db.scalar(select(func.count(DeveloperFollow.id)).where(DeveloperFollow.follower_id == user.id, DeveloperFollow.following_id.in_(visible_developers))) or 0, "likes": db.scalar(select(func.count(ProjectLike.id)).where(ProjectLike.user_id == user.id, ProjectLike.project_id.in_(visible_projects))) or 0, "bookmarks": db.scalar(select(func.count(ProjectBookmark.id)).where(ProjectBookmark.user_id == user.id, ProjectBookmark.project_id.in_(visible_projects))) or 0}
                context.update({"developer": developer, "project_counts": counts, "profile_completion": round(completed * 100 / 6), "recent_projects": db.scalars(select(Project).where(Project.owner_id == user.id).order_by(Project.updated_at.desc(), Project.id.desc()).limit(5)).all(), "media_usage": media_usage, "media_usage_percent": min(100, round(media_usage * 100 / media_limit))})
                context["social_counts"] = social_counts
            return render(templates, request, settings, db, "dashboard.html" if kind == "dashboard" else "form.html", context)

    @router.get("/dashboard")
    def dashboard(request: Request):
        return account_page(request, "dashboard")

    @router.get("/settings")
    @router.get("/settings/profile")
    def profile_page(request: Request):
        if request.url.path == "/settings":
            return RedirectResponse("/settings/profile", 303)
        return account_page(request, "profile")

    @router.post("/settings/profile")
    async def profile_update(request: Request):
        form = await request.form()
        require_csrf(request, form)
        def update():
            with factory.begin() as db:
                user, _ = current_user(request, db, settings)
                if not user:
                    raise HTTPException(401, "login_required")
                name = str(form.get("display_name", "")).strip()
                locale = str(form.get("locale", ""))
                theme = str(form.get("theme", ""))
                if not 1 <= len(name) <= 100 or locale not in LANGUAGES or theme not in ("light", "dark", "system"):
                    raise HTTPException(422, "invalid_input")
                user.profile.display_name = name
                user.profile.locale = locale
                user.profile.theme = theme
                db.add(AuditLog(actor_id=user.id, action="account.profile.updated", target_type="user", target_id=user.id))
                return locale, theme
        locale, theme = await run_in_threadpool(update)
        response = RedirectResponse("/settings/profile?notice=profile_saved", 303)
        response.set_cookie("devhub_locale", locale, secure=settings.app_env == "production", httponly=True, samesite="lax", path="/", max_age=31536000)
        response.set_cookie("devhub_theme", theme, secure=settings.app_env == "production", httponly=True, samesite="lax", path="/", max_age=31536000)
        return response

    @router.get("/settings/security")
    def security_page(request: Request):
        return account_page(request, "password")

    @router.get("/settings/email")
    def email_page(request: Request):
        return account_page(request, "email_change")

    @router.post("/settings/email")
    async def request_email_change(request: Request):
        form = await request.form()
        require_csrf(request, form)
        email = str(form.get("email", "")).strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254:
            raise HTTPException(422, "invalid_input")
        def enforce_limit():
            with factory.begin() as db:
                user, _ = current_user(request, db, settings)
                if not user:
                    raise HTTPException(401, "login_required")
                limit_request(db, f"email-change:{user.id}", 5, 3600)
        await run_in_threadpool(enforce_limit)
        def create_request():
            with factory.begin() as db:
                user, _ = current_user(request, db, settings)
                if not user:
                    raise HTTPException(401, "login_required")
                if not verify_password(str(form.get("current_password", "")), user.password_hash):
                    raise HTTPException(422, "invalid_input")
                if db.scalar(select(User.id).where(User.email == email)) is not None:
                    raise HTTPException(409, "account_exists")
                db.execute(update(EmailChangeToken).where(EmailChangeToken.user_id == user.id, EmailChangeToken.consumed_at.is_(None)).values(consumed_at=utcnow()))
                token = new_token()
                db.add(EmailChangeToken(user_id=user.id, new_email=email, token_hash=digest(token), expires_at=utcnow() + timedelta(seconds=settings.auth_verification_ttl_seconds)))
                return token
        token = await run_in_threadpool(create_request)
        try:
            await run_in_threadpool(send_mail, settings, email, "Confirm your Glitter DevHub email change", f"Open {settings.base_url}/verify-new-email?token={quote(token)} and confirm the action.")
        except Exception as exc:
            raise HTTPException(503, "email_failed") from exc
        return RedirectResponse("/settings/email?notice=email_requested", 303)

    @router.get("/verify-new-email")
    def verify_new_email_page(request: Request):
        with factory() as db:
            return render(templates, request, settings, db, "form.html", {"kind": "email_verify", "token": request.query_params.get("token", "")})

    @router.post("/verify-new-email")
    async def verify_new_email(request: Request):
        form = await request.form()
        require_csrf(request, form)
        def enforce_limit():
            with factory.begin() as db:
                host = request.client.host if request.client else "unknown"
                limit_request(db, f"email-change-verify:{host}", 10, 3600)
        await run_in_threadpool(enforce_limit)
        def consume():
            with factory.begin() as db:
                token = db.scalar(select(EmailChangeToken).where(EmailChangeToken.token_hash == digest(str(form.get("token", "")))).with_for_update())
                if not token or token.consumed_at or token.expires_at <= utcnow():
                    raise HTTPException(400, "token_invalid")
                user = db.get(User, token.user_id, with_for_update=True)
                if not user or user.status != "active" or db.scalar(select(User.id).where(User.email == token.new_email, User.id != user.id)) is not None:
                    raise HTTPException(400, "token_invalid")
                token.consumed_at = utcnow()
                db.execute(update(EmailChangeToken).where(EmailChangeToken.user_id == user.id, EmailChangeToken.consumed_at.is_(None)).values(consumed_at=utcnow()))
                user.email = token.new_email
                user.email_verified_at = utcnow()
                revoke_sessions(db, user.id)
                db.add(AuditLog(actor_id=user.id, action="email.changed", target_type="user", target_id=user.id))
        await run_in_threadpool(consume)
        response = RedirectResponse("/login?notice=email_changed", 303)
        response.delete_cookie(settings.session_cookie_name)
        return response

    @router.post("/settings/password")
    async def password_change(request: Request):
        form = await request.form()
        require_csrf(request, form)
        def update():
            with factory.begin() as db:
                user, _ = current_user(request, db, settings)
                if not user:
                    raise HTTPException(401, "login_required")
                password = str(form.get("password", ""))
                if not verify_password(str(form.get("current_password", "")), user.password_hash) or not 12 <= len(password) <= 1024 or password != form.get("confirm_password"):
                    raise HTTPException(422, "invalid_input")
                user.password_hash = hasher.hash(password)
                revoke_sessions(db, user.id)
                db.add(AuditLog(actor_id=user.id, action="account.password.changed", target_type="user", target_id=user.id))
        await run_in_threadpool(update)
        response = RedirectResponse("/login?notice=password_changed", 303)
        response.delete_cookie(settings.session_cookie_name)
        return response

    @router.get("/settings/sessions")
    def sessions_page(request: Request):
        with factory() as db:
            user, session = current_user(request, db, settings)

            if user is None or session is None:
                return RedirectResponse("/login", 303)

            sessions = db.scalars(
                select(UserSession)
                .where(
                    UserSession.user_id == user.id,
                    UserSession.revoked_at.is_(None),
                    UserSession.expires_at > utcnow(),
                )
                .order_by(UserSession.created_at.desc())
            ).all()

            return render(
                templates,
                request,
                settings,
                db,
                "sessions.html",
                {
                    "kind": "sessions",
                    "sessions": sessions,
                    "current_session_id": session.id,
                    "other_session_count": sum(item.id != session.id for item in sessions),
                },
            )

    @router.post("/settings/sessions/revoke")
    async def session_revoke(request: Request):
        form = await request.form()
        require_csrf(request, form)
        def revoke():
            with factory.begin() as db:
                user, current = current_user(request, db, settings)

                if user is None or current is None:
                    raise HTTPException(401, "login_required")
                if form.get("other") == "on":
                    sessions = db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.id != current.id, UserSession.revoked_at.is_(None))).all()
                else:
                    try:
                        session_id = int(str(form.get("session_id", "")))
                    except ValueError:
                        raise HTTPException(422, "invalid_input") from None
                    sessions = db.scalars(select(UserSession).where(UserSession.user_id == user.id, UserSession.id == session_id, UserSession.revoked_at.is_(None))).all()
                current_revoked = any(item.id == current.id for item in sessions)
                for item in sessions:
                    item.revoked_at = utcnow()
                db.add(AuditLog(actor_id=user.id, action="account.sessions.revoked", target_type="user", target_id=user.id))
                return current_revoked
        current_revoked = await run_in_threadpool(revoke)
        response = RedirectResponse("/login" if current_revoked else "/settings/sessions", 303)
        if current_revoked:
            response.delete_cookie(settings.session_cookie_name)
        return response

    def admin_page(request, section, item_id=None):
        with factory() as db:
            user, _ = current_user(request, db, settings)
            if not user:
                return RedirectResponse("/login", 303)
            permission = "audit.read" if section == "audit" else "roles.read" if section == "roles" else "users.read" if section == "users" else "admin.access"
            if not has_permission(db, user.id, "admin.access") or (permission != "admin.access" and not has_permission(db, user.id, permission)):
                raise HTTPException(403, "forbidden")
            if section == "users":
                if item_id is not None:
                    items = [db.scalar(select(User).options(selectinload(User.profile)).where(User.id == item_id))]
                    if items[0] is None:
                        raise HTTPException(404, "not_found")
                    developer_avatars = {items[0].id: db.scalar(select(DeveloperProfile.avatar_media_id).where(DeveloperProfile.user_id == items[0].id))}
                else:
                    query = select(User).options(selectinload(User.profile))
                    search = request.query_params.get("q", "").strip()[:100]
                    status = request.query_params.get("status", "")
                    role = request.query_params.get("role", "")
                    if search:
                        query = query.where(or_(User.username.like(f"%{search}%"), User.email.like(f"%{search}%")))
                    if status in ("active", "pending", "suspended"):
                        query = query.where(User.status == status)
                    if role:
                        query = query.join(UserRole).join(Role).where(Role.name == role)
                    try:
                        page_number = max(1, min(int(request.query_params.get("page", "1")), 10000))
                    except ValueError:
                        page_number = 1
                    items = db.scalars(query.order_by(User.id.desc()).limit(50).offset((page_number - 1) * 50)).all()
                    user_ids = [item.id for item in items]
                    role_rows = db.execute(select(UserRole.user_id, Role.name).join(Role).where(UserRole.user_id.in_(user_ids))).all() if user_ids else []
                    user_roles = {user_id: [] for user_id in user_ids}
                    for user_id, role_name in role_rows:
                        user_roles[user_id].append(role_name)
                    developer_avatars = dict(db.execute(select(DeveloperProfile.user_id, DeveloperProfile.avatar_media_id).where(DeveloperProfile.user_id.in_(user_ids))).all()) if user_ids else {}
            elif section == "roles":
                items = db.scalars(select(Role)).all()
                role_order = {name: index for index, name in enumerate(("member", "developer", "moderator", "administrator"))}
                items.sort(key=lambda item: (role_order.get(item.name, len(role_order)), item.id))
                role_counts = dict(db.execute(select(UserRole.role_id, func.count()).group_by(UserRole.role_id)).all())
                grants = db.execute(select(RolePermission.role_id, Permission.name).join(Permission)).all()
                role_permissions = {item.id: [] for item in items}
                for role_id, permission_name in grants:
                    role_permissions[role_id].append(permission_name)
            elif section == "audit":
                query = select(AuditLog)
                search = request.query_params.get("q", "").strip()[:100]
                event = request.query_params.get("event", "").strip()[:80]
                date_from = request.query_params.get("from", "")
                date_to = request.query_params.get("to", "")
                zone_name = request.query_params.get("timezone", "")[:100]
                try:
                    audit_zone = ZoneInfo(zone_name) if zone_name else timezone.utc
                except (ValueError, ZoneInfoNotFoundError):
                    audit_zone = timezone.utc
                if search:
                    query = query.join(User, AuditLog.actor_id == User.id).where(User.username.like(f"%{search}%"))
                if event:
                    query = query.where(AuditLog.action == event)
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_from):
                    try:
                        local_start = datetime.fromisoformat(date_from).replace(tzinfo=audit_zone)
                        query = query.where(AuditLog.created_at >= local_start.astimezone(timezone.utc).replace(tzinfo=None))
                    except ValueError:
                        pass
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_to):
                    try:
                        local_end = (datetime.fromisoformat(date_to) + timedelta(days=1)).replace(tzinfo=audit_zone)
                        query = query.where(AuditLog.created_at < local_end.astimezone(timezone.utc).replace(tzinfo=None))
                    except ValueError:
                        pass
                try:
                    page_number = max(1, min(int(request.query_params.get("page", "1")), 10000))
                except ValueError:
                    page_number = 1
                items = db.scalars(query.order_by(AuditLog.id.desc()).limit(50).offset((page_number - 1) * 50)).all()
                actor_ids = [item.actor_id for item in items if item.actor_id]
                actors = {actor.id: actor.username for actor in db.scalars(select(User).where(User.id.in_(actor_ids))).all()} if actor_ids else {}
            else:
                statistics = {status: db.scalar(select(func.count()).select_from(User).where(User.status == status)) for status in ("active", "pending", "suspended")}
                statistics["total"] = db.scalar(select(func.count()).select_from(User))
                recent_users = db.scalars(select(User).order_by(User.created_at.desc()).limit(5)).all()
                recent_audit = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(5)).all()
                return render(templates, request, settings, db, "admin.html", {"admin_section": "home", "statistics": statistics, "recent_users": recent_users, "recent_audit": recent_audit, "admin_permissions": {name: has_permission(db, user.id, name) for name in ("users.read", "users.manage", "roles.read", "roles.manage", "audit.read", "catalog.read", "content.read", "social.read")}})
            extra = {"items": [item for item in items if item], "admin_section": "user" if item_id is not None else section, "admin_permissions": {name: has_permission(db, user.id, name) for name in ("users.read", "users.manage", "roles.read", "roles.manage", "audit.read", "catalog.read", "content.read", "social.read")}}
            if section == "users":
                extra["developer_avatars"] = developer_avatars
            if item_id is not None:
                extra["assigned_roles"] = set(db.scalars(select(Role.name).join(UserRole).where(UserRole.user_id == item_id)).all())
                extra["roles"] = db.scalars(select(Role).order_by(Role.id)).all()
            if section == "users" and item_id is None:
                extra["page_number"] = page_number
                extra["user_roles"] = user_roles
            if section == "roles":
                extra.update({"role_counts": role_counts, "role_permissions": role_permissions})
            if section == "audit":
                extra.update({"page_number": page_number, "actors": actors})
            return render(templates, request, settings, db, "admin.html", extra)

    def require_admin_manage(request, db, permission):
        actor, _ = current_user(request, db, settings)
        if actor is None or not has_permission(db, actor.id, "admin.access") or not has_permission(db, actor.id, permission):
            raise HTTPException(403, "forbidden")
        return actor

    def protect_last_admin(db, target):
        db.scalar(select(Role).where(Role.name == "administrator").with_for_update())
        is_admin = db.scalar(select(UserRole).where(UserRole.user_id == target.id, UserRole.role_id == 3))
        if is_admin and target.status == "active":
            count = db.scalar(select(func.count()).select_from(User).join(UserRole).where(UserRole.role_id == 3, User.status == "active"))
            if count <= 1:
                raise HTTPException(409, "last_administrator")

    @router.post("/admin/users/{user_id}/status")
    async def change_status(request: Request, user_id: int):
        form = await request.form()
        require_csrf(request, form)
        status = str(form.get("status", ""))
        if status not in ("active", "suspended"):
            raise HTTPException(422, "invalid_input")
        def update():
            with factory.begin() as db:
                actor = require_admin_manage(request, db, "users.manage")
                target = db.get(User, user_id, with_for_update=True)
                if target is None:
                    raise HTTPException(404, "not_found")
                if status == "suspended" and target.status == "active":
                    if actor.id == target.id:
                        raise HTTPException(409, "self_role_change")
                    protect_last_admin(db, target)
                target.status = status
                if status == "suspended":
                    revoke_sessions(db, target.id)
                db.add(AuditLog(actor_id=actor.id, action="account." + status, target_type="user", target_id=target.id))
        await run_in_threadpool(update)
        return RedirectResponse(f"/admin/users/{user_id}", 303)

    @router.post("/admin/users/{user_id}/roles")
    async def change_role(request: Request, user_id: int):
        form = await request.form()
        require_csrf(request, form)
        role_name = str(form.get("role", ""))
        operation = str(form.get("operation", ""))
        if operation not in ("assign", "revoke"):
            raise HTTPException(422, "invalid_input")
        def update():
            with factory.begin() as db:
                actor = require_admin_manage(request, db, "roles.manage")
                target = db.get(User, user_id, with_for_update=True)
                role = db.scalar(select(Role).where(Role.name == role_name))
                if target is None or role is None:
                    raise HTTPException(404, "not_found")
                if role.name == "administrator":
                    db.scalar(select(Role).where(Role.name == "administrator").with_for_update())
                    if operation == "revoke":
                        if actor.id == target.id:
                            raise HTTPException(409, "self_role_change")
                        protect_last_admin(db, target)
                relation = db.get(UserRole, (target.id, role.id))
                if operation == "assign" and relation is None:
                    db.add(UserRole(user_id=target.id, role_id=role.id))
                elif operation == "revoke" and relation is not None:
                    db.delete(relation)
                else:
                    return
                db.add(AuditLog(actor_id=actor.id, action="role." + operation, target_type="user", target_id=target.id))
        await run_in_threadpool(update)
        return RedirectResponse(f"/admin/users/{user_id}", 303)

    @router.get("/admin")
    def admin(request: Request):
        return admin_page(request, "home")

    @router.get("/admin/users")
    def admin_users(request: Request):
        return admin_page(request, "users")

    @router.get("/admin/users/{user_id}")
    def admin_user(request: Request, user_id: int):
        return admin_page(request, "users", user_id)

    @router.get("/admin/roles")
    def admin_roles(request: Request):
        return admin_page(request, "roles")

    @router.get("/admin/audit-logs")
    def admin_audit(request: Request):
        return admin_page(request, "audit")

    return router
