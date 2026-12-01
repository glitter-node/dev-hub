from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.mysql import insert
from urllib.parse import quote

from app.core.collaboration import visible_filter, grant_filter, public_filter, responsible_user, ownership, public_project, personal_owner
from app.core.communication import blocked, project_access, release_access, require_participant
from app.core.models import CommunicationPreference, DeveloperFollow, DeveloperProfile, DirectConversationParticipant, DiscussionReply, DirectMessage, Notification, Project, ProjectComment, ProjectDiscussion, Release, ReleaseComment, ReleaseNotificationJob, User, UserBlock, OrganizationInvite, ProjectCollaborator, ProjectOwnershipTransfer, Organization, OrganizationMember, OrganizationProject


EVENT_BITS = {"project_comment": 1, "release_comment": 2, "comment_reply": 4, "release_reply": 4, "discussion": 8, "discussion_reply": 16, "follow": 32, "message": 64, "release": 128, "organization_invite": 256, "project_invite": 512, "ownership_invite": 1024}


def notify(db, settings, recipient_id, actor_id, kind, target_id):
    if not settings.communication_enabled or not settings.notifications_enabled or recipient_id == actor_id or kind not in EVENT_BITS:
        return
    recipient = db.get(User, recipient_id)
    if recipient is None or recipient.status != "active":
        return
    if blocked(db, recipient_id, actor_id):
        return
    preference = db.get(CommunicationPreference, recipient_id)
    if preference and not preference.notification_flags & EVENT_BITS[kind]:
        return
    event_key = f"{kind}:{target_id}"
    statement = insert(Notification).values(recipient_id=recipient_id, actor_id=actor_id, kind=kind, target_id=target_id, event_key=event_key)
    db.execute(statement.on_duplicate_key_update(id=Notification.id))


def process_release_job(db, settings, release_id):
    release = db.get(Release, release_id)
    project = db.get(Project, release.project_id, with_for_update=True, populate_existing=True) if release else None
    if project is None:
        return 0
    release = db.get(Release, release_id, with_for_update=True, populate_existing=True)
    job = db.get(ReleaseNotificationJob, release_id, with_for_update=True, populate_existing=True)
    if job is None or job.completed or release is None:
        return 0
    if project is None or ownership(db,project) or not public_project(db,project) or release.visibility != "public" or release.status not in {"published", "archived"} or release.restricted:
        job.completed = True
        return 0
    followers = db.execute(select(DeveloperFollow.id, DeveloperFollow.follower_id).where(DeveloperFollow.following_id == personal_owner(project), DeveloperFollow.id > job.last_follow_id, DeveloperFollow.id <= job.max_follow_id).order_by(DeveloperFollow.id).limit(100)).all()
    for follower in followers:
        notify(db, settings, follower.follower_id, personal_owner(project), "release", release_id)
    if followers:
        job.last_follow_id = followers[-1].id
    if len(followers) < 100:
        job.completed = True
    return len(followers)


def notification_visible_filter(user_id, collaboration_enabled=False):
    project_visible = visible_filter(user_id, collaboration_enabled)
    public_release = and_(project_visible, or_(Release.visibility == "public", grant_filter(user_id, collaboration_enabled, "release_manager")), Release.status.in_(("published", "archived")), Release.restricted.is_(False)) if collaboration_enabled else and_(public_filter(), Release.visibility == "public", Release.status.in_(("published", "archived")), Release.restricted.is_(False))
    project_comment = select(ProjectComment.id).join(Project, Project.id == ProjectComment.project_id).where(ProjectComment.id == Notification.target_id, ProjectComment.deleted_at.is_(None), ProjectComment.hidden.is_(False), ProjectComment.moderation_hidden.is_(False), project_visible).exists()
    release_comment = select(ReleaseComment.id).join(Release, Release.id == ReleaseComment.release_id).join(Project, Project.id == Release.project_id).where(ReleaseComment.id == Notification.target_id, ReleaseComment.deleted_at.is_(None), ReleaseComment.hidden.is_(False), ReleaseComment.moderation_hidden.is_(False), public_release).exists()
    discussion = select(ProjectDiscussion.id).join(Project, Project.id == ProjectDiscussion.project_id).where(ProjectDiscussion.id == Notification.target_id, ProjectDiscussion.deleted_at.is_(None), ProjectDiscussion.hidden.is_(False), ProjectDiscussion.moderation_hidden.is_(False), project_visible).exists()
    discussion_reply = select(DiscussionReply.id).join(ProjectDiscussion, ProjectDiscussion.id == DiscussionReply.discussion_id).join(Project, Project.id == ProjectDiscussion.project_id).where(DiscussionReply.id == Notification.target_id, DiscussionReply.deleted_at.is_(None), DiscussionReply.hidden.is_(False), DiscussionReply.moderation_hidden.is_(False), ProjectDiscussion.deleted_at.is_(None), ProjectDiscussion.hidden.is_(False), ProjectDiscussion.moderation_hidden.is_(False), project_visible).exists()
    message = select(DirectMessage.id).join(DirectConversationParticipant, DirectConversationParticipant.conversation_id == DirectMessage.conversation_id).where(DirectMessage.id == Notification.target_id, DirectConversationParticipant.user_id == user_id).exists()
    follow = select(DeveloperFollow.id).join(DeveloperProfile, DeveloperProfile.user_id == DeveloperFollow.follower_id).join(User, User.id == DeveloperFollow.follower_id).where(DeveloperFollow.id == Notification.target_id, DeveloperFollow.follower_id == Notification.actor_id, DeveloperFollow.following_id == user_id, DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False), User.status == "active").exists()
    release = select(Release.id).join(Project, Project.id == Release.project_id).where(Release.id == Notification.target_id, public_filter(), Release.visibility == "public", Release.status.in_(("published", "archived")), Release.restricted.is_(False)).exists()
    blocked_pair = select(UserBlock.blocker_id).where(or_(and_(UserBlock.blocker_id == user_id, UserBlock.blocked_id == Notification.actor_id), and_(UserBlock.blocked_id == user_id, UserBlock.blocker_id == Notification.actor_id))).exists()
    visible = or_(
        and_(Notification.kind.in_(("project_comment", "comment_reply")), project_comment),
        and_(Notification.kind.in_(("release_comment", "release_reply")), release_comment),
        and_(Notification.kind == "discussion", discussion),
        and_(Notification.kind == "discussion_reply", discussion_reply),
        and_(Notification.kind == "message", message),
        and_(Notification.kind == "follow", follow),
        and_(Notification.kind == "release", release),
    )
    if collaboration_enabled:
        org_invite = select(OrganizationInvite.organization_id).where(OrganizationInvite.organization_id == Notification.target_id, OrganizationInvite.user_id == user_id).exists()
        project_invite = select(ProjectCollaborator.project_id).where(ProjectCollaborator.project_id == Notification.target_id, ProjectCollaborator.user_id == user_id, ProjectCollaborator.accepted.is_(False)).exists()
        transfer_invite = select(ProjectOwnershipTransfer.project_id).where(ProjectOwnershipTransfer.project_id == Notification.target_id, ProjectOwnershipTransfer.recipient_id == user_id).exists()
        visible = or_(visible, and_(Notification.kind == "organization_invite", org_invite), and_(Notification.kind == "project_invite", project_invite), and_(Notification.kind == "ownership_invite", transfer_invite))
    return and_(Notification.recipient_id == user_id, ~blocked_pair, visible)


def visible_unread_count(db, user_id, collaboration_enabled=False):
    return db.scalar(select(func.count(Notification.id)).where(notification_visible_filter(user_id, collaboration_enabled), Notification.read_at.is_(None))) or 0


def target_path(db, item, viewer, settings=None):
    try:
        if blocked(db, viewer.id, item.actor_id):
            return None
        if item.kind in {"project_comment", "comment_reply"}:
            comment = db.get(ProjectComment, item.target_id)
            if comment is None or comment.deleted_at or comment.hidden or comment.moderation_hidden:
                return None
            project_access(db, comment.project_id, viewer, settings)
            return f"/communication/projects/{comment.project_id}/comments"
        if item.kind in {"release_comment", "release_reply"}:
            comment = db.get(ReleaseComment, item.target_id)
            if comment is None or comment.deleted_at or comment.hidden or comment.moderation_hidden:
                return None
            project, release = release_access(db, comment.release_id, viewer, settings=settings)
            return f"/communication/releases/{comment.release_id}/comments"
        if item.kind in {"discussion", "discussion_reply"}:
            reply = db.get(DiscussionReply, item.target_id) if item.kind == "discussion_reply" else None
            if item.kind == "discussion_reply" and reply is None:
                return None
            discussion = db.get(ProjectDiscussion, reply.discussion_id if reply else item.target_id)
            if discussion is None or discussion.deleted_at or discussion.hidden or discussion.moderation_hidden or reply and (reply.deleted_at or reply.hidden or reply.moderation_hidden):
                return None
            project = project_access(db, discussion.project_id, viewer, settings)
            return f"/projects/{quote(project.owner.username, safe='')}/{quote(project.slug, safe='')}/discussions/{discussion.id}"
        if item.kind == "message":
            message = db.get(DirectMessage, item.target_id)
            if message is None:
                return None
            require_participant(db, message.conversation_id, viewer)
            return f"/messages/{message.conversation_id}"
        if item.kind == "release":
            project, release = release_access(db, item.target_id, viewer, settings=settings)
            if project.visibility != "public" or release.visibility != "public":
                return None
            return f"/projects/{quote(project.owner.username, safe='')}/{quote(project.slug, safe='')}/releases/{release.id}"
        if item.kind in {"organization_invite", "project_invite", "ownership_invite"}:
            if not settings or not settings.collaboration_enabled or item.recipient_id != viewer.id:
                return None
            if item.kind == "organization_invite":
                pending = db.get(OrganizationInvite,(item.target_id,viewer.id))
            elif item.kind == "project_invite":
                pending = db.get(ProjectCollaborator,(item.target_id,viewer.id))
                pending = pending if pending and not pending.accepted else None
            else:
                pending = db.get(ProjectOwnershipTransfer,item.target_id)
                pending = pending if pending and pending.recipient_id == viewer.id else None
            return "/organizations" if pending else None
        if item.kind == "follow":
            relation = db.get(DeveloperFollow, item.target_id)
            actor = db.get(User, item.actor_id)
            profile = db.get(DeveloperProfile, item.actor_id)
            return f"/developers/{quote(actor.username, safe='')}" if relation and relation.follower_id == item.actor_id and relation.following_id == item.recipient_id and actor and actor.status == "active" and profile and profile.visibility == "public" and not profile.moderation_restricted else None
    except HTTPException:
        return None
    return None
