from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload

from app.core.collaboration import can_view_project, delegated
from app.core.models import CommunicationPreference, DeveloperFollow, DirectConversationParticipant, Project, Release, User, UserBlock
from app.core.security import limit_request
from app.core.web import current_user


def require_feature(settings, feature=None):
    if not settings.communication_enabled or feature and not getattr(settings, feature):
        raise HTTPException(404, "not_found")


def require_member(request, db, settings):
    user, _ = current_user(request, db, settings)
    if user is None:
        raise HTTPException(401, "login_required")
    return user


def project_access(db, project_id, viewer, settings=None, lock=False):
    query = select(Project).options(selectinload(Project.owner)).where(Project.id == project_id)
    project = db.scalar(query.with_for_update().execution_options(populate_existing=True) if lock else query)
    if not can_view_project(db, settings, project, getattr(viewer,"id",None),lock):
        raise HTTPException(404, "not_found")
    return project


def require_project_writable(project):
    if project.development_status == "archived":
        raise HTTPException(409, "communication_project_read_only")


def release_access(db, release_id, viewer, write=False, settings=None):
    release = db.get(Release, release_id)
    if release is None:
        raise HTTPException(404, "not_found")
    project = project_access(db, release.project_id, viewer, settings, write)
    if write:
        release = db.get(Release,release_id,with_for_update=True,populate_existing=True)
        if release is None or release.project_id != project.id:
            raise HTTPException(404,"not_found")
    if (not (settings and settings.collaboration_enabled) and (project.visibility != "public" or release.visibility != "public")) or release.status == "draft" or release.restricted or release.visibility != "public" and not delegated(db,settings,project,getattr(viewer,"id",None),"release_manager",write):
        raise HTTPException(404, "not_found")
    if write and release.status != "published":
        raise HTTPException(409, "release_invalid_transition")
    return project, release


def require_author(item, user):
    if item.author_id != user.id:
        raise HTTPException(404, "not_found")


def require_participant(db, conversation_id, user):
    participant = db.get(DirectConversationParticipant, (conversation_id, user.id))
    if participant is None:
        raise HTTPException(404, "not_found")
    return participant


def blocked(db, first_id, second_id):
    return db.scalar(select(UserBlock.blocker_id).where(or_(
        (UserBlock.blocker_id == first_id) & (UserBlock.blocked_id == second_id),
        (UserBlock.blocker_id == second_id) & (UserBlock.blocked_id == first_id),
    ))) is not None


def message_allowed(db, sender_id, recipient_id):
    if sender_id == recipient_id or blocked(db, sender_id, recipient_id):
        return False
    recipient = db.get(User, recipient_id)
    if recipient is None or recipient.status != "active":
        return False
    preference = db.get(CommunicationPreference, recipient_id)
    policy = preference.message_policy if preference else "following"
    if policy == "everyone":
        return True
    if policy == "nobody":
        return False
    return db.scalar(select(DeveloperFollow.id).where(DeveloperFollow.follower_id == recipient_id, DeveloperFollow.following_id == sender_id)) is not None


def bounded_text(value, maximum):
    text = str(value or "").strip()
    if not text or len(text) > maximum or "\x00" in text:
        raise HTTPException(422, "invalid_input")
    return text


def page_number(request):
    value = request.query_params.get("page", "1")
    if not value.isascii() or not value.isdigit() or len(value) > 6:
        return 1
    return max(1, min(int(value), 10000))


def communication_limit(db, kind, user_id, maximum, seconds):
    limit_request(db, f"communication:{kind}:{user_id}", maximum, seconds)
