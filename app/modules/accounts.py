from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.core.models import AuditLog, User, UserSession, utcnow, Role
from app.core.security import hasher, require_csrf, revoke_sessions, verify_password
from app.core.web import LANGUAGES, current_user, has_permission, render


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def account_page(request, kind, extra=None):
        with factory() as db:
            user, session = current_user(request, db, settings)
            if user is None or session is None:
                return RedirectResponse("/login", 303)
            return render(templates, request, settings, db, "page.html" if kind in ("dashboard", "sessions") else "form.html", {"kind": kind, "current_session_id": session.id, **(extra or {})})

    @router.get("/dashboard")
    def dashboard(request: Request):
        return account_page(request, "dashboard")

    @router.get("/settings")
    @router.get("/settings/profile")
    def profile_page(request: Request):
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
        await run_in_threadpool(update)
        return RedirectResponse("/settings/profile", 303)

    @router.get("/settings/security")
    def security_page(request: Request):
        return account_page(request, "password")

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
                "page.html",
                {
                    "kind": "sessions",
                    "sessions": sessions,
                    "current_session_id": session.id,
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
        response = RedirectResponse("/settings/sessions", 303)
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
                items = [db.get(User, item_id)] if item_id is not None else db.scalars(select(User).order_by(User.id.desc()).limit(100)).all()
            elif section == "roles":
                items = db.scalars(select(Role).order_by(Role.id)).all()
            elif section == "audit":
                items = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(100)).all()
            else:
                return render(templates, request, settings, db, "page.html", {"kind": "admin"})
            return render(templates, request, settings, db, "admin.html", {"items": [item for item in items if item], "admin_section": "user" if item_id is not None else "/admin/" + ("audit-logs" if section == "audit" else section)})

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
