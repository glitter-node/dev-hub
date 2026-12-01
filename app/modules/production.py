from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import load_only
from starlette.concurrency import run_in_threadpool

from app.core.database import check_database
from app.core.models import AuditLog, PrivacyRequest, User, utcnow
from app.core.production import production_checks, schema_revision_matches
from app.core.security import get_session, limit_request, require_csrf
from app.core.web import CATALOG, current_user, locale_for, permission_names, render

KINDS = ("access", "correction", "deletion", "other")
STATUSES = ("open", "in_review", "closed", "withdrawn")
TRANSITIONS = {"open": ("in_review", "closed"), "in_review": ("closed",), "closed": ("in_review",), "withdrawn": ()}
PAGE_SIZE = 20


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def member(request, db, locked=False):
        user, _ = current_user(request, db, settings)
        if not user:
            raise HTTPException(401, "login_required")
        if locked:
            user = db.get(User, user.id, with_for_update=True, populate_existing=True)
            session = get_session(db, request.cookies.get(settings.session_cookie_name), lock=True)
            if not user or user.status != "active" or not session or session.user_id != user.id:
                raise HTTPException(401, "login_required")
        return user

    def operator(request, db, locked=False):
        user = member(request, db, locked)
        permissions = permission_names(db, user.id)
        required = {"admin.access", "privacy.requests.read"}
        if locked:
            required.add("privacy.requests.manage")
        if not required.issubset(permissions):
            raise HTTPException(403, "forbidden")
        return user, {name: True for name in permissions}

    def listing(db, query, before):
        if before is not None:
            query = query.where(PrivacyRequest.id < before)
        rows = db.scalars(query.options(load_only(PrivacyRequest.id, PrivacyRequest.kind, PrivacyRequest.status)).order_by(PrivacyRequest.id.desc()).limit(PAGE_SIZE + 1)).all()
        return rows[:PAGE_SIZE], rows[PAGE_SIZE - 1].id if len(rows) > PAGE_SIZE else None

    @router.get("/status")
    def service_status(request: Request):
        state = "maintenance" if settings.maintenance_mode else "available"
        if state == "available":
            try:
                if settings.production_enabled:
                    if not schema_revision_matches(request.app.state.engine):
                        state = "unavailable"
                else:
                    check_database(request.app.state.engine)
            except Exception:
                state = "unavailable"
        status = 200 if state == "available" else 503
        headers = {"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"}
        if status == 503:
            headers["Retry-After"] = str(settings.maintenance_retry_seconds)
        if "application/json" in request.headers.get("accept", "").lower():
            return JSONResponse({"status": state}, status_code=status, headers=headers)
        locale = locale_for(request, settings)
        return templates.TemplateResponse(request=request, name="service_status.html", context={"locale": locale, "words": CATALOG[locale], "settings": settings, "service_state": state, "service_notice": getattr(request.app.state, "service_notice", None)}, status_code=status, headers=headers)

    @router.get("/admin/production")
    def admin_production(request: Request):
        with factory() as db:
            user = member(request, db)
            permissions = permission_names(db, user.id)
            if not {"admin.access", "audit.read"}.issubset(permissions):
                raise HTTPException(403, "forbidden")
            try:
                checks = production_checks(settings, request.app.state.engine, db.connection())
            except Exception:
                checks = {"schema_revision_matches": False}
            return render(templates, request, settings, db, "production_admin.html", {"admin_section": "production", "admin_permissions": {name: True for name in permissions}, "production_checks": checks})

    @router.get("/dashboard/privacy")
    def privacy_list(request: Request, before: int | None = None):
        with factory() as db:
            user = member(request, db)
            rows, next_before = listing(db, select(PrivacyRequest).where(PrivacyRequest.user_id == user.id), before)
            return render(templates, request, settings, db, "privacy_requests.html", {"privacy_rows": rows, "next_before": next_before, "privacy_kinds": KINDS})

    @router.post("/dashboard/privacy")
    async def privacy_submit(request: Request):
        if not settings.privacy_requests_enabled:
            raise HTTPException(503, "production_privacy_closed")
        form = await request.form()
        require_csrf(request, form)
        kind, body = form.get("kind"), form.get("body", "")
        if kind not in KINDS or not isinstance(body, str) or not 1 <= len(body.strip()) <= 2000:
            raise HTTPException(422, "invalid_input")
        def create():
            with factory.begin() as db:
                user = member(request, db, True)
                limit_request(db, f"privacy-request:{user.id}", 3, 86400)
                item = PrivacyRequest(user_id=user.id, kind=kind, body=body.strip(), response="")
                db.add(item)
                db.flush()
                db.add(AuditLog(actor_id=user.id, action="privacy.request.created", target_type="privacy_request", target_id=item.id))
                return item.id
        item_id = await run_in_threadpool(create)
        return RedirectResponse(f"/dashboard/privacy/{item_id}", 303)

    @router.get("/dashboard/privacy/{item_id}")
    def privacy_detail(request: Request, item_id: int):
        with factory() as db:
            user = member(request, db)
            item = db.scalar(select(PrivacyRequest).where(PrivacyRequest.id == item_id, PrivacyRequest.user_id == user.id))
            if not item:
                raise HTTPException(404, "not_found")
            return render(templates, request, settings, db, "privacy_requests.html", {"privacy_item": item})

    @router.post("/dashboard/privacy/{item_id}/withdraw")
    async def privacy_withdraw(request: Request, item_id: int):
        form = await request.form()
        require_csrf(request, form)
        def change():
            with factory.begin() as db:
                user = member(request, db, True)
                item = db.scalar(select(PrivacyRequest).where(PrivacyRequest.id == item_id, PrivacyRequest.user_id == user.id).with_for_update())
                if not item:
                    raise HTTPException(404, "not_found")
                if item.status not in ("open", "in_review") or form.get("revision") != str(item.revision):
                    raise HTTPException(409, "production_privacy_changed")
                item.status = "withdrawn"
                item.body = item.response = ""
                item.updated_at = item.text_cleared_at = utcnow()
                item.revision += 1
                db.add(AuditLog(actor_id=user.id, action="privacy.request.withdrawn", target_type="privacy_request", target_id=item.id))
        await run_in_threadpool(change)
        return RedirectResponse(f"/dashboard/privacy/{item_id}", 303)

    @router.get("/admin/privacy")
    def privacy_admin(request: Request, before: int | None = None, status: str = "open"):
        if status not in (*STATUSES, "all"):
            raise HTTPException(422, "invalid_input")
        with factory() as db:
            _, permissions = operator(request, db)
            query = select(PrivacyRequest)
            if status != "all":
                query = query.where(PrivacyRequest.status == status)
            rows, next_before = listing(db, query, before)
            return render(templates, request, settings, db, "privacy_admin.html", {"admin_section": "privacy", "admin_permissions": permissions, "privacy_rows": rows, "next_before": next_before, "privacy_statuses": (*STATUSES, "all"), "privacy_filter": status})

    @router.get("/admin/privacy/{item_id}")
    def privacy_admin_detail(request: Request, item_id: int):
        with factory() as db:
            user, permissions = operator(request, db)
            item = db.get(PrivacyRequest, item_id)
            if not item:
                raise HTTPException(404, "not_found")
            return render(templates, request, settings, db, "privacy_admin.html", {"admin_section": "privacy", "admin_permissions": permissions, "privacy_item": item, "privacy_transitions": TRANSITIONS[item.status] if item.text_cleared_at is None and item.user_id != user.id else ()})

    @router.post("/admin/privacy/{item_id}")
    async def privacy_admin_update(request: Request, item_id: int):
        form = await request.form()
        require_csrf(request, form)
        status, response = form.get("status"), form.get("response", "")
        if status not in STATUSES or not isinstance(response, str) or not 1 <= len(response.strip()) <= 2000:
            raise HTTPException(422, "invalid_input")
        def change():
            with factory.begin() as db:
                user, _ = operator(request, db, True)
                item = db.get(PrivacyRequest, item_id, with_for_update=True)
                if not item:
                    raise HTTPException(404, "not_found")
                if item.user_id == user.id:
                    raise HTTPException(403, "forbidden")
                if item.text_cleared_at is not None or form.get("revision") != str(item.revision) or status not in TRANSITIONS[item.status]:
                    raise HTTPException(409, "production_privacy_changed")
                item.status = status
                item.response = response.strip()
                item.updated_at = utcnow()
                item.revision += 1
                db.add(AuditLog(actor_id=user.id, action="privacy.request.reviewed", target_type="privacy_request", target_id=item.id, details=status))
        await run_in_threadpool(change)
        return RedirectResponse(f"/admin/privacy/{item_id}", 303)

    return router
