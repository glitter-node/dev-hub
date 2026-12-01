from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, or_, select

from app.core.communication import bounded_text, page_number, require_member
from app.core.models import ContentReport, DeveloperProfile, ModerationAction, ModerationPolicy, Organization, Project, Release, User, utcnow
from app.core.moderation import PUBLIC_MODELS, STATUSES, account_status, record, require_permission, restriction_state, set_restriction, target_row, target_subject, transition, warn
from app.core.security import require_csrf
from app.core.web import has_permission, render


PAGE_SIZE = 20


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def staff(request, db, permission="moderation.read"):
        user = require_member(request, db, settings)
        return require_permission(db, settings, user, permission)

    def admin_context(db, user):
        return {"admin_section": "moderation", "admin_permissions": {name: has_permission(db, user.id, name) for name in ("users.read", "roles.read", "audit.read", "catalog.read", "content.read", "social.read")}, "can_manage": has_permission(db, user.id, "moderation.manage"), "can_enforce": has_permission(db, user.id, "moderation.enforce"), "can_settings": has_permission(db, user.id, "moderation.settings")}

    def paginate(db, request, query):
        page = page_number(request)
        rows = db.scalars(query.limit(PAGE_SIZE + 1).offset((page - 1) * PAGE_SIZE)).all()
        return {"items": rows[:PAGE_SIZE], "page": page, "more": len(rows) > PAGE_SIZE}

    @router.get("/admin/moderation")
    def dashboard(request: Request):
        with factory() as db:
            actor = staff(request, db)
            counts = dict(db.execute(select(ContentReport.status, func.count(ContentReport.id)).group_by(ContentReport.status)).all())
            return render(templates, request, settings, db, "moderation_admin.html", {**admin_context(db, actor), "section": "dashboard", "counts": counts, "statuses": sorted(STATUSES)})

    @router.get("/admin/moderation/targets/{kind}")
    def targets(request: Request, kind: str):
        with factory() as db:
            actor = staff(request, db, "moderation.enforce")
            model = PUBLIC_MODELS.get(kind)
            if model is None:
                raise HTTPException(404, "not_found")
            if kind == "developer":
                query = select(DeveloperProfile).join(User, User.id == DeveloperProfile.user_id).order_by(DeveloperProfile.user_id.desc())
                field = User.username
            else:
                query = select(model).order_by(model.id.desc())
                field = model.title if kind == "release" else model.name
            restricted = model.restricted if kind == "release" else model.moderation_restricted
            if kind == "release":
                from app.core.collaboration import public_filter
                query = query.join(Project, Project.id == Release.project_id).where(or_(restricted.is_(True), (Release.visibility == "public") & Release.status.in_(("published", "archived")) & public_filter()))
            elif kind == "project":
                from app.core.collaboration import public_filter
                query = query.where(or_(restricted.is_(True), public_filter()))
            elif kind == "developer":
                query = query.where(or_(restricted.is_(True), (model.visibility == "public") & (User.status == "active")))
            else:
                query = query.where(or_(restricted.is_(True), model.visibility == "public"))
            term = request.query_params.get("q", "").strip()[:100]
            if term:
                query = query.where(field.contains(term, autoescape=True))
            state = request.query_params.get("state", "")
            if state in {"restricted", "visible"}:
                query = query.where(restricted.is_(state == "restricted"))
            data = paginate(db, request, query)
            rows = [{"id": item.user_id if kind == "developer" else item.id, "name": item.user.username if kind == "developer" else item.title if kind == "release" else item.name, "restricted": restriction_state(kind, item)} for item in data.pop("items")]
            return render(templates, request, settings, db, "moderation_admin.html", {**admin_context(db, actor), **data, "section": "targets", "kind": kind, "rows": rows, "term": term, "state": state})

    @router.post("/admin/moderation/targets/{kind}/{target_id}")
    async def target_action(request: Request, kind: str, target_id: int):
        form = await request.form()
        require_csrf(request, form)
        action = str(form.get("action", ""))
        reason = bounded_text(form.get("reason"), 500)
        with factory.begin() as db:
            actor = staff(request, db, "moderation.enforce")
            if kind not in PUBLIC_MODELS or action not in {"restrict", "restore"}:
                raise HTTPException(422, "invalid_input")
            item = target_row(db, kind, target_id, True)
            if item is None:
                raise HTTPException(404, "not_found")
            if not restriction_state(kind, item):
                from app.core.moderation import public_report_target
                public_report_target(db, settings, kind, target_id)
            set_restriction(db, actor, kind, item, action == "restrict", reason)
        return RedirectResponse(f"/admin/moderation/targets/{kind}", 303)

    @router.post("/admin/moderation/reports/{report_id}/action")
    async def report_action(request: Request, report_id: int):
        form = await request.form()
        require_csrf(request, form)
        action = str(form.get("action", ""))
        reason = bounded_text(form.get("reason"), 500)
        with factory.begin() as db:
            actor = staff(request, db, "moderation.manage")
            report = db.get(ContentReport, report_id, with_for_update=True, populate_existing=True)
            if report is None:
                raise HTTPException(404, "not_found")
            subject_id = report.target_author_id
            if subject_id is None:
                subject_id = target_subject(db, report.target_type, target_row(db, report.target_type, report.target_id))
            if actor.id in (report.reporter_id, subject_id):
                raise HTTPException(403, "forbidden")
            if action in STATUSES:
                transition(db, actor, report, action, reason)
            elif action in {"warn", "restrict", "restore"}:
                require_permission(db, settings, actor, "moderation.enforce")
                if report.status != "in_review":
                    raise HTTPException(409, "moderation_invalid_transition")
                item = target_row(db, report.target_type, report.target_id, True) if report.target_type != "message" or action == "warn" and report.target_author_id is None else None
                if action == "warn":
                    subject = subject_id or target_subject(db, report.target_type, item)
                    warn(db, actor, subject, reason, report.id)
                else:
                    set_restriction(db, actor, report.target_type, item, action == "restrict", reason, report.id)
            else:
                raise HTTPException(422, "invalid_input")
        return RedirectResponse(f"/admin/communication/reports/{report_id}", 303)

    @router.get("/admin/moderation/accounts")
    def accounts(request: Request):
        with factory() as db:
            actor = staff(request, db, "moderation.enforce")
            if not has_permission(db, actor.id, "admin.access") or not has_permission(db, actor.id, "users.manage"):
                raise HTTPException(403, "forbidden")
            term = request.query_params.get("q", "").strip()[:40]
            query = select(User).where(User.status.in_(("active", "suspended"))).order_by(User.id.desc())
            if term:
                query = query.where(User.username.contains(term, autoescape=True))
            data = paginate(db, request, query)
            return render(templates, request, settings, db, "moderation_admin.html", {**admin_context(db, actor), **data, "section": "accounts", "term": term})

    @router.post("/admin/moderation/accounts/{user_id}")
    async def account_action(request: Request, user_id: int):
        form = await request.form()
        require_csrf(request, form)
        action = str(form.get("action", ""))
        reason = bounded_text(form.get("reason"), 500)
        with factory.begin() as db:
            actor = staff(request, db, "moderation.enforce")
            if not has_permission(db, actor.id, "admin.access") or not has_permission(db, actor.id, "users.manage"):
                raise HTTPException(403, "forbidden")
            if action == "warn":
                warn(db, actor, user_id, reason)
            elif action in {"suspend", "reinstate"}:
                account_status(db, actor, user_id, "suspended" if action == "suspend" else "active", reason)
            else:
                raise HTTPException(422, "invalid_input")
        return RedirectResponse("/admin/moderation/accounts", 303)

    @router.get("/admin/moderation/history")
    def history(request: Request):
        with factory() as db:
            actor = staff(request, db, "moderation.enforce")
            query = select(ModerationAction).order_by(ModerationAction.id.desc())
            action = request.query_params.get("action", "")
            if action in STATUSES | {"warn", "restrict", "restore", "suspend", "reinstate", "activate", "policy_update"}:
                query = query.where(ModerationAction.action == action)
            return render(templates, request, settings, db, "moderation_admin.html", {**admin_context(db, actor), **paginate(db, request, query), "section": "history", "action_filter": action, "actions": sorted(STATUSES | {"warn", "restrict", "restore", "suspend", "reinstate", "activate", "policy_update"})})

    @router.get("/admin/moderation/settings")
    def configuration(request: Request):
        with factory() as db:
            actor = staff(request, db, "moderation.settings")
            keys = ("registration_enabled", "maintenance_mode", "policies_ready", "auth_email_verification_required", "communication_enabled", "content_reporting_enabled", "collaboration_enabled", "moderation_enabled", "direct_messages_enabled", "release_upload_enabled", "release_download_enabled")
            return render(templates, request, settings, db, "moderation_admin.html", {**admin_context(db, actor), "section": "settings", "flags": [(key, getattr(settings, key)) for key in keys], "policy": db.get(ModerationPolicy, 1)})

    @router.post("/admin/moderation/settings")
    async def update_configuration(request: Request):
        form = await request.form()
        require_csrf(request, form)
        reason = bounded_text(form.get("reason"), 500)
        limit = str(form.get("reports_per_hour", ""))
        intake = str(form.get("intake_enabled", ""))
        if limit not in {str(value) for value in range(1, 11)} or intake not in {"0", "1"}:
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            actor = staff(request, db, "moderation.settings")
            policy = db.get(ModerationPolicy, 1, with_for_update=True, populate_existing=True)
            if policy is None:
                raise HTTPException(503, "moderation_intake_closed")
            if policy.intake_enabled != (intake == "1") or policy.reports_per_hour != int(limit):
                policy.intake_enabled = intake == "1"
                policy.reports_per_hour = int(limit)
                policy.updated_by = actor.id
                policy.updated_at = utcnow()
                record(db, actor.id, "policy", 1, "policy_update", f"Intake={intake}; limit={limit}; {reason}"[:500])
        return RedirectResponse("/admin/moderation/settings", 303)

    @router.get("/dashboard/moderation")
    def personal(request: Request):
        with factory() as db:
            user = require_member(request, db, settings)
            if not settings.moderation_enabled:
                raise HTTPException(404, "not_found")
            page = page_number(request)
            reports = db.execute(select(ContentReport.id, ContentReport.target_type, ContentReport.status, ContentReport.created_at).where(ContentReport.reporter_id == user.id).order_by(ContentReport.id.desc()).limit(PAGE_SIZE + 1).offset((page - 1) * PAGE_SIZE)).all()
            actions = db.scalars(select(ModerationAction).where(ModerationAction.subject_id == user.id, ModerationAction.action.in_(("warn", "restrict", "restore", "suspend", "reinstate", "activate"))).order_by(ModerationAction.id.desc()).limit(PAGE_SIZE + 1).offset((page - 1) * PAGE_SIZE)).all()
            return render(templates, request, settings, db, "moderation_personal.html", {"reports": reports[:PAGE_SIZE], "actions": actions[:PAGE_SIZE], "page": page, "more": len(reports) > PAGE_SIZE or len(actions) > PAGE_SIZE})

    return router
