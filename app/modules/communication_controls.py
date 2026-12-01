from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.exc import IntegrityError

from app.core.collaboration import can_manage
from app.core.moderation import PUBLIC_MODELS, STATUSES, TRANSITIONS, public_report_target, snapshot, restriction_state, target_row, require_permission, report_intake_limit
from app.core.communication import bounded_text, communication_limit, page_number, project_access, release_access, require_feature, require_member, require_participant
from app.core.communication_notifications import EVENT_BITS, process_release_job
from app.core.models import AuditLog, CommunicationPreference, ContentReport, ModerationAction, DirectMessage, DiscussionReply, ProjectComment, ProjectDiscussion, ReleaseComment, ReleaseNotificationJob, User, UserBlock
from app.core.security import require_csrf
from app.core.web import has_permission, render


REASONS = {"spam", "harassment", "abuse", "inappropriate", "privacy", "other"}
TARGETS = {"discussion", "discussion_reply", "project_comment", "release_comment", "message"}
TARGET_FLAGS = {"discussion": "discussions_enabled", "discussion_reply": "discussions_enabled", "project_comment": "project_comments_enabled", "release_comment": "release_comments_enabled", "message": "direct_messages_enabled"}


def report_target(db, user, kind, target_id, settings=None):
    if kind in PUBLIC_MODELS:
        return public_report_target(db, settings, kind, target_id)
    if kind == "discussion":
        item = db.get(ProjectDiscussion, target_id)
        if item and not item.hidden and not item.moderation_hidden and not item.deleted_at:
            project_access(db, item.project_id, user, settings)
            return item, item.author_id
    elif kind == "discussion_reply":
        item = db.get(DiscussionReply, target_id)
        if item and not item.hidden and not item.moderation_hidden and not item.deleted_at:
            discussion = db.get(ProjectDiscussion, item.discussion_id)
            if discussion and not discussion.hidden and not discussion.moderation_hidden and not discussion.deleted_at:
                project_access(db, discussion.project_id, user, settings)
                return item, item.author_id
    elif kind == "project_comment":
        item = db.get(ProjectComment, target_id)
        if item and not item.hidden and not item.moderation_hidden and not item.deleted_at:
            project_access(db, item.project_id, user, settings)
            return item, item.author_id
    elif kind == "release_comment":
        item = db.get(ReleaseComment, target_id)
        if item and not item.hidden and not item.moderation_hidden and not item.deleted_at:
            project, release = release_access(db, item.release_id, user, settings=settings)
            return item, item.author_id
    elif kind == "message":
        item = db.get(DirectMessage, target_id)
        if item:
            require_participant(db, item.conversation_id, user)
            return item, item.sender_id
    raise HTTPException(404, "not_found")


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def settings_context(db, user, page, policy=None, selected_events=None, settings_error=None):
        pref = db.get(CommunicationPreference, user.id)
        block_total = db.scalar(select(func.count(UserBlock.blocked_id)).where(UserBlock.blocker_id == user.id)) or 0
        rows = db.scalars(select(UserBlock).where(UserBlock.blocker_id == user.id).order_by(UserBlock.blocked_id).limit(20).offset((page - 1) * 20)).all()
        people = {person.id: person for person in db.scalars(select(User).where(User.id.in_([row.blocked_id for row in rows]))).all()} if rows else {}
        flags = pref.notification_flags if pref else 2047
        return {"policy": policy if policy is not None else pref.message_policy if pref else "following", "selected_events": selected_events if selected_events is not None else {event for event, bit in EVENT_BITS.items() if flags & bit}, "event_bits": {event: bit for event, bit in EVENT_BITS.items() if settings.collaboration_enabled or bit < 256}, "blocks": rows, "people": people, "page": page, "block_total": block_total, "settings_error": settings_error}

    @router.get("/communication/settings")
    def preferences(request: Request):
        require_feature(settings)
        with factory() as db:
            user = require_member(request, db, settings)
            page = page_number(request)
            return render(templates, request, settings, db, "communication_settings.html", settings_context(db, user, page))

    @router.post("/communication/settings")
    async def save_preferences(request: Request):
        require_feature(settings)
        form = await request.form()
        require_csrf(request, form)
        policy = str(form.get("message_policy", ""))
        if policy not in {"following", "everyone", "nobody"}:
            with factory() as db:
                user = require_member(request, db, settings)
                selected = {event for event in EVENT_BITS if event != "release_reply" and (settings.collaboration_enabled or EVENT_BITS[event] < 256) and form.get(f"event_{event}") == "on"}
                return render(templates, request, settings, db, "communication_settings.html", settings_context(db, user, 1, policy=policy, selected_events=selected, settings_error="invalid_input"), status_code=422)
        flags = sum(bit for event, bit in EVENT_BITS.items() if event != "release_reply" and (settings.collaboration_enabled or EVENT_BITS[event] < 256) and form.get(f"event_{event}") == "on")
        with factory.begin() as db:
            user = require_member(request, db, settings)
            row = db.get(CommunicationPreference, user.id, with_for_update=True)
            if row is None:
                row = CommunicationPreference(user_id=user.id)
                db.add(row)
            row.message_policy = policy
            row.notification_flags = flags if settings.collaboration_enabled else flags | ((row.notification_flags if row.notification_flags is not None else 2047) & ~255)
        return RedirectResponse("/communication/settings?notice=saved", 303)

    @router.post("/communication/projects/{project_id}/settings")
    async def project_settings(request: Request, project_id: int):
        require_feature(settings)
        form = await request.form()
        require_csrf(request, form)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project = project_access(db, project_id, user, settings, True)
            if not can_manage(db, settings, project, user.id, True):
                raise HTTPException(404, "not_found")
            project.discussions_enabled = form.get("discussions") == "on"
            project.project_comments_enabled = form.get("project_comments") == "on"
            project.release_comments_enabled = form.get("release_comments") == "on"
            path = f"/dashboard/projects/{project.id}?notice=communication_saved"
        return RedirectResponse(path, 303)

    @router.post("/communication/blocks")
    async def block(request: Request):
        require_feature(settings)
        form = await request.form()
        require_csrf(request, form)
        username = bounded_text(form.get("username"), 40)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            target = db.scalar(select(User).where(User.username == username, User.status == "active"))
            if target is None or target.id == user.id:
                raise HTTPException(422, "invalid_input")
            statement = insert(UserBlock).values(blocker_id=user.id, blocked_id=target.id)
            db.execute(statement.on_duplicate_key_update(blocked_id=UserBlock.blocked_id))
        return RedirectResponse("/communication/settings?notice=blocked", 303)

    @router.post("/communication/blocks/{user_id}/remove")
    async def unblock(request: Request, user_id: int):
        require_feature(settings)
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = require_member(request, db, settings)
            row = db.get(UserBlock, (user.id, user_id))
            if row is None:
                raise HTTPException(404, "not_found")
            db.delete(row)
        return RedirectResponse("/communication/settings?notice=unblocked", 303)

    @router.get("/communication/reports/{kind}/{target_id}")
    def report_form(request: Request, kind: str, target_id: int):
        require_feature(settings, "content_reporting_enabled")
        if kind in PUBLIC_MODELS and settings.moderation_enabled:
            pass
        elif kind in TARGETS:
            require_feature(settings, TARGET_FLAGS[kind])
        else:
            raise HTTPException(404, "not_found")
        with factory() as db:
            user = require_member(request, db, settings)
            report_intake_limit(db, settings)
            item, author_id = report_target(db, user, kind, target_id, settings)
            if author_id == user.id:
                raise HTTPException(422, "invalid_input")
            return render(templates, request, settings, db, "communication_report.html", {"kind": kind, "target_id": target_id, "reasons": sorted(REASONS)})

    @router.post("/communication/reports/{kind}/{target_id}")
    async def report(request: Request, kind: str, target_id: int):
        require_feature(settings, "content_reporting_enabled")
        if kind in PUBLIC_MODELS and settings.moderation_enabled:
            pass
        elif kind in TARGETS:
            require_feature(settings, TARGET_FLAGS[kind])
        else:
            raise HTTPException(404, "not_found")
        form = await request.form()
        require_csrf(request, form)
        reason = str(form.get("reason", ""))
        description = str(form.get("description", "")).strip()
        if reason not in REASONS or len(description) > settings.report_description_max_length or "\x00" in description:
            raise HTTPException(422, "invalid_input")
        try:
            with factory.begin() as db:
                user = require_member(request, db, settings)
                item, author_id = report_target(db, user, kind, target_id, settings)
                if author_id == user.id:
                    raise HTTPException(422, "invalid_input")
                communication_limit(db, "report", user.id, report_intake_limit(db, settings), 3600)
                existing = db.scalar(select(ContentReport.id).where(ContentReport.reporter_id == user.id, ContentReport.target_type == kind, ContentReport.target_id == target_id))
                if existing:
                    raise HTTPException(409, "duplicate_report")
                db.add(ContentReport(reporter_id=user.id, target_type=kind, target_id=target_id, reason=reason, description=description, message_evidence=item.body if kind == "message" else None, target_author_id=author_id, evidence=snapshot(kind, item) if settings.moderation_enabled else None))
        except IntegrityError as exc:
            if not getattr(exc.orig, "args", ()) or exc.orig.args[0] != 1062:
                raise
            raise HTTPException(409, "duplicate_report") from exc
        return RedirectResponse("/dashboard/moderation?notice=report_submitted" if settings.moderation_enabled else "/communication/settings?notice=report_submitted", 303)

    @router.get("/admin/communication/reports")
    def received_reports(request: Request):
        if not settings.moderation_enabled:
            require_feature(settings, "content_reporting_enabled")
        with factory() as db:
            user = require_member(request, db, settings)
            if settings.moderation_enabled:
                require_permission(db, settings, user, "moderation.read")
            elif not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "moderation.read"):
                raise HTTPException(403, "forbidden")
            page = page_number(request)
            query = select(ContentReport.id, ContentReport.target_type, ContentReport.reason, ContentReport.status, ContentReport.created_at)
            status = request.query_params.get("status", "")
            target = request.query_params.get("target", "")
            if status in STATUSES:
                query = query.where(ContentReport.status == status)
            if target in TARGETS | set(PUBLIC_MODELS):
                query = query.where(ContentReport.target_type == target)
            total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
            rows = db.execute(query.order_by(ContentReport.id.desc()).limit(20).offset((page - 1) * 20)).all()
            jobs = db.scalars(select(ReleaseNotificationJob).where(ReleaseNotificationJob.completed.is_(False)).order_by(ReleaseNotificationJob.release_id).limit(20)).all() if settings.notifications_enabled and has_permission(db, user.id, "admin.access") and has_permission(db, user.id, "release.manage") else []
            return render(templates, request, settings, db, "communication_reports_admin.html", {"rows": rows, "jobs": jobs, "page": page, "total": total, "status_filter": status, "target_filter": target, "statuses": sorted(STATUSES), "targets": sorted(TARGETS | set(PUBLIC_MODELS))})

    @router.get("/admin/communication/reports/{report_id}")
    def report_detail(request: Request, report_id: int):
        if not settings.moderation_enabled:
            require_feature(settings, "content_reporting_enabled")
        with factory() as db:
            user = require_member(request, db, settings)
            if settings.moderation_enabled:
                require_permission(db, settings, user, "moderation.read")
            elif not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "moderation.read"):
                raise HTTPException(403, "forbidden")
            report = db.get(ContentReport, report_id)
            if report is None:
                raise HTTPException(404, "not_found")
            page = page_number(request)
            history = db.scalars(select(ModerationAction).where(ModerationAction.report_id == report.id).order_by(ModerationAction.id.desc()).limit(21).offset((page - 1) * 20)).all() if settings.moderation_enabled else []
            can_manage = settings.moderation_enabled and has_permission(db, user.id, "moderation.manage") and user.id not in (report.reporter_id, report.target_author_id)
            can_enforce = can_manage and has_permission(db, user.id, "moderation.enforce")
            item = target_row(db, report.target_type, report.target_id) if can_enforce and report.target_type != "message" else None
            restricted = restriction_state(report.target_type, item)
            return render(templates, request, settings, db, "communication_report_detail_admin.html", {"report": report, "history": history[:20], "page": page, "more": len(history) > 20, "transitions": sorted(TRANSITIONS.get(report.status, set())), "can_review": can_manage, "can_enforce": can_enforce, "restricted": restricted})

    @router.post("/admin/communication/release-notifications/{release_id}/process")
    async def release_notifications(request: Request, release_id: int):
        require_feature(settings, "notifications_enabled")
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = require_member(request, db, settings)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "release.manage"):
                raise HTTPException(403, "forbidden")
            if db.get(ReleaseNotificationJob, release_id) is None:
                raise HTTPException(404, "not_found")
            process_release_job(db, settings, release_id)
            db.add(AuditLog(actor_id=user.id, action="release.notifications.processed", target_type="release", target_id=release_id))
        return RedirectResponse("/admin/communication/release-notifications", 303)

    @router.get("/admin/communication/release-notifications")
    def release_notification_jobs(request: Request):
        require_feature(settings, "notifications_enabled")
        with factory() as db:
            user = require_member(request, db, settings)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "release.manage"):
                raise HTTPException(403, "forbidden")
            page = page_number(request)
            total = db.scalar(select(func.count(ReleaseNotificationJob.release_id)).where(ReleaseNotificationJob.completed.is_(False))) or 0
            jobs = db.scalars(select(ReleaseNotificationJob).where(ReleaseNotificationJob.completed.is_(False)).order_by(ReleaseNotificationJob.release_id).limit(20).offset((page - 1) * 20)).all()
            return render(templates, request, settings, db, "communication_reports_admin.html", {"rows": [], "jobs": jobs, "page": page, "total": total, "jobs_only": True})

    return router
