from fastapi import HTTPException
from sqlalchemy import select

from app.core.models import AuditLog, ContentReport, DeveloperProfile, DirectMessage, DiscussionReply, ModerationAction, ModerationPolicy, Organization, Project, ProjectComment, ProjectDiscussion, Release, ReleaseComment, User, utcnow
from app.core.security import revoke_sessions
from app.core.web import has_permission


PUBLIC_MODELS = {"project": Project, "developer": DeveloperProfile, "organization": Organization, "release": Release}
COMMUNICATION_MODELS = {"discussion": ProjectDiscussion, "discussion_reply": DiscussionReply, "project_comment": ProjectComment, "release_comment": ReleaseComment, "message": DirectMessage}
STATUSES = {"received", "in_review", "resolved", "dismissed"}
TRANSITIONS = {"received": {"in_review"}, "in_review": {"resolved", "dismissed", "received"}, "resolved": {"in_review"}, "dismissed": {"in_review"}}


def require_permission(db, settings, user, permission):
    if not settings.moderation_enabled:
        raise HTTPException(404, "not_found")
    if user is None or not has_permission(db, user.id, "moderation.read") or (permission != "moderation.read" and not has_permission(db, user.id, permission)):
        raise HTTPException(403, "forbidden")
    return user


def target_row(db, kind, target_id, lock=False):
    model = PUBLIC_MODELS.get(kind) or COMMUNICATION_MODELS.get(kind)
    if model is None:
        return None
    return db.get(model, target_id, with_for_update=lock, populate_existing=lock)


def target_subject(db, kind, item):
    if item is None:
        return None
    if kind == "project":
        from app.core.collaboration import responsible_user
        return responsible_user(db, item)
    if kind == "release":
        return item.created_by
    if kind == "developer":
        return item.user_id
    if kind == "organization":
        return item.owner_id
    if kind == "message":
        return item.sender_id
    return item.author_id


def public_report_target(db, settings, kind, target_id):
    from app.core.collaboration import public_project
    item = target_row(db, kind, target_id)
    if item is None:
        raise HTTPException(404, "not_found")
    if kind == "project":
        allowed = public_project(db, item)
    elif kind == "developer":
        user = db.get(User, item.user_id)
        allowed = item.visibility == "public" and not item.moderation_restricted and user and user.status == "active"
    elif kind == "organization":
        allowed = settings.collaboration_enabled and item.visibility == "public" and not item.moderation_restricted
    elif kind == "release":
        allowed = item.status in {"published", "archived"} and item.visibility == "public" and not item.restricted and public_project(db, db.get(Project, item.project_id))
    else:
        allowed = False
    if not allowed:
        raise HTTPException(404, "not_found")
    return item, target_subject(db, kind, item)


def snapshot(kind, item):
    if kind == "message":
        return None
    if kind == "project":
        value = "\n".join((item.name, item.summary, item.description or ""))
    elif kind == "developer":
        value = item.headline or ""
    elif kind == "organization":
        value = "\n".join((item.name, item.description or ""))
    elif kind == "release":
        value = "\n".join((item.version, item.title, item.summary, item.notes))
    elif kind == "discussion":
        value = "\n".join((item.title, item.body))
    else:
        value = item.body
    return value[:5000]


def record(db, actor_id, kind, target_id, action, reason, subject_id=None, report_id=None):
    db.add(ModerationAction(actor_id=actor_id, subject_id=subject_id, report_id=report_id, target_type=kind, target_id=target_id, action=action, reason=reason))
    db.add(AuditLog(actor_id=actor_id, action="moderation." + action, target_type=kind, target_id=target_id, details=f"Report #{report_id}" if report_id else None))


def transition(db, actor, report, status, reason):
    if status not in TRANSITIONS.get(report.status, set()):
        raise HTTPException(409, "moderation_invalid_transition")
    report.status = status
    report.reviewer_id = actor.id
    report.reviewed_at = utcnow()
    record(db, actor.id, report.target_type, report.target_id, status, reason, report_id=report.id)


def restriction_state(kind, item):
    if item is None or kind == "message":
        return None
    if kind == "release":
        return bool(item.restricted)
    if kind in PUBLIC_MODELS:
        return bool(item.moderation_restricted)
    return bool(item.moderation_hidden)


def set_restriction(db, actor, kind, item, restricted, reason, report_id=None):
    state = restriction_state(kind, item)
    if state is None or state == restricted or getattr(item, "deleted_at", None):
        raise HTTPException(409, "moderation_invalid_transition")
    if kind == "release":
        item.restricted = restricted
        item.restriction_reason = reason if restricted else None
    elif kind in PUBLIC_MODELS:
        item.moderation_restricted = restricted
    else:
        if restricted:
            item.moderation_previous_hidden = item.hidden
            item.hidden = True
        else:
            item.hidden = item.moderation_previous_hidden
            item.moderation_previous_hidden = False
        item.moderation_hidden = restricted
    target_id = item.user_id if kind == "developer" else item.id
    record(db, actor.id, kind, target_id, "restrict" if restricted else "restore", reason, target_subject(db, kind, item), report_id)


def warn(db, actor, subject_id, reason, report_id=None):
    if subject_id is None or subject_id == actor.id or db.get(User, subject_id) is None:
        raise HTTPException(422, "invalid_input")
    record(db, actor.id, "user", subject_id, "warn", reason, subject_id, report_id)


def account_status(db, actor, subject_id, status, reason):
    from app.core.models import Role, UserRole
    if status not in {"active", "suspended"} or actor.id == subject_id:
        raise HTTPException(422, "invalid_input")
    role = db.scalar(select(Role).where(Role.name == "administrator").with_for_update())
    subject = db.get(User, subject_id, with_for_update=True, populate_existing=True)
    if role is None:
        raise HTTPException(409, "last_administrator")
    if subject is None:
        raise HTTPException(404, "not_found")
    if subject.status == status or subject.status == "pending":
        raise HTTPException(409, "moderation_invalid_transition")
    if status == "suspended" and db.get(UserRole, (subject.id, role.id), with_for_update=True, populate_existing=True):
        admins = db.scalars(select(User.id).join(UserRole).where(UserRole.role_id == role.id, User.status == "active").with_for_update()).all()
        if len(admins) <= 1:
            raise HTTPException(409, "last_administrator")
    subject.status = status
    if status == "suspended":
        revoke_sessions(db, subject.id)
    record(db, actor.id, "user", subject.id, "suspend" if status == "suspended" else "reinstate", reason, subject.id)


def report_intake_limit(db, settings):
    if not settings.moderation_enabled:
        return 10
    policy = db.get(ModerationPolicy, 1)
    if policy is None or not policy.intake_enabled:
        raise HTTPException(503, "moderation_intake_closed")
    return min(10, max(1, policy.reports_per_hour))
