from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.dialects.mysql import insert
from urllib.parse import quote

from app.core.communication import blocked, project_access, release_access, require_participant
from app.core.models import CommunicationPreference, DeveloperFollow, DeveloperProfile, DirectConversationParticipant, DiscussionReply, DirectMessage, Notification, Project, ProjectComment, ProjectDiscussion, Release, ReleaseComment, ReleaseNotificationJob, User, UserBlock


EVENT_BITS = {"project_comment": 1, "release_comment": 2, "comment_reply": 4, "release_reply": 4, "discussion": 8, "discussion_reply": 16, "follow": 32, "message": 64, "release": 128}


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
    job = db.get(ReleaseNotificationJob, release_id, with_for_update=True)
    if job is None or job.completed:
        return 0
    release = db.get(Release, release_id)
    project = db.get(Project, release.project_id) if release else None
    if project is None or project.visibility != "public" or release.visibility != "public" or release.status not in {"published", "archived"} or release.restricted:
        job.completed = True
        return 0
    followers = db.execute(select(DeveloperFollow.id, DeveloperFollow.follower_id).where(DeveloperFollow.following_id == project.owner_id, DeveloperFollow.id > job.last_follow_id, DeveloperFollow.id <= job.max_follow_id).order_by(DeveloperFollow.id).limit(100)).all()
    for follower in followers:
        notify(db, settings, follower.follower_id, project.owner_id, "release", release_id)
    if followers:
        job.last_follow_id = followers[-1].id
    if len(followers) < 100:
        job.completed = True
    return len(followers)


def notification_visible_filter(user_id):
    owner_active = select(User.id).where(User.id == Project.owner_id, User.status == "active").exists()
    project_visible = or_(Project.owner_id == user_id, and_(Project.visibility == "public", owner_active))
    public_release = and_(project_visible, Project.visibility == "public", Release.visibility == "public", Release.status.in_(("published", "archived")), Release.restricted.is_(False))
    project_comment = select(ProjectComment.id).join(Project, Project.id == ProjectComment.project_id).where(ProjectComment.id == Notification.target_id, ProjectComment.deleted_at.is_(None), ProjectComment.hidden.is_(False), project_visible).exists()
    release_comment = select(ReleaseComment.id).join(Release, Release.id == ReleaseComment.release_id).join(Project, Project.id == Release.project_id).where(ReleaseComment.id == Notification.target_id, ReleaseComment.deleted_at.is_(None), ReleaseComment.hidden.is_(False), public_release).exists()
    discussion = select(ProjectDiscussion.id).join(Project, Project.id == ProjectDiscussion.project_id).where(ProjectDiscussion.id == Notification.target_id, ProjectDiscussion.deleted_at.is_(None), ProjectDiscussion.hidden.is_(False), project_visible).exists()
    discussion_reply = select(DiscussionReply.id).join(ProjectDiscussion, ProjectDiscussion.id == DiscussionReply.discussion_id).join(Project, Project.id == ProjectDiscussion.project_id).where(DiscussionReply.id == Notification.target_id, DiscussionReply.deleted_at.is_(None), DiscussionReply.hidden.is_(False), ProjectDiscussion.deleted_at.is_(None), ProjectDiscussion.hidden.is_(False), project_visible).exists()
    message = select(DirectMessage.id).join(DirectConversationParticipant, DirectConversationParticipant.conversation_id == DirectMessage.conversation_id).where(DirectMessage.id == Notification.target_id, DirectConversationParticipant.user_id == user_id).exists()
    follow = select(DeveloperFollow.id).join(DeveloperProfile, DeveloperProfile.user_id == DeveloperFollow.follower_id).join(User, User.id == DeveloperFollow.follower_id).where(DeveloperFollow.id == Notification.target_id, DeveloperFollow.follower_id == Notification.actor_id, DeveloperFollow.following_id == user_id, DeveloperProfile.visibility == "public", User.status == "active").exists()
    release = select(Release.id).join(Project, Project.id == Release.project_id).where(Release.id == Notification.target_id, public_release).exists()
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
    return and_(Notification.recipient_id == user_id, ~blocked_pair, visible)


def visible_unread_count(db, user_id):
    return db.scalar(select(func.count(Notification.id)).where(notification_visible_filter(user_id), Notification.read_at.is_(None))) or 0


def target_path(db, item, viewer):
    try:
        if blocked(db, viewer.id, item.actor_id):
            return None
        if item.kind in {"project_comment", "comment_reply"}:
            comment = db.get(ProjectComment, item.target_id)
            if comment is None or comment.deleted_at or comment.hidden:
                return None
            project_access(db, comment.project_id, viewer)
            return f"/communication/projects/{comment.project_id}/comments"
        if item.kind in {"release_comment", "release_reply"}:
            comment = db.get(ReleaseComment, item.target_id)
            if comment is None or comment.deleted_at or comment.hidden:
                return None
            project, release = release_access(db, comment.release_id, viewer)
            if project.visibility != "public" or release.visibility != "public":
                return None
            return f"/communication/releases/{comment.release_id}/comments"
        if item.kind in {"discussion", "discussion_reply"}:
            reply = db.get(DiscussionReply, item.target_id) if item.kind == "discussion_reply" else None
            if item.kind == "discussion_reply" and reply is None:
                return None
            discussion = db.get(ProjectDiscussion, reply.discussion_id if reply else item.target_id)
            if discussion is None or discussion.deleted_at or discussion.hidden or reply and (reply.deleted_at or reply.hidden):
                return None
            project = project_access(db, discussion.project_id, viewer)
            return f"/projects/{quote(project.owner.username, safe='')}/{quote(project.slug, safe='')}/discussions/{discussion.id}"
        if item.kind == "message":
            message = db.get(DirectMessage, item.target_id)
            if message is None:
                return None
            require_participant(db, message.conversation_id, viewer)
            return f"/messages/{message.conversation_id}"
        if item.kind == "release":
            project, release = release_access(db, item.target_id, viewer)
            if project.visibility != "public" or release.visibility != "public":
                return None
            return f"/projects/{quote(project.owner.username, safe='')}/{quote(project.slug, safe='')}/releases/{release.id}"
        if item.kind == "follow":
            relation = db.get(DeveloperFollow, item.target_id)
            actor = db.get(User, item.actor_id)
            profile = db.get(DeveloperProfile, item.actor_id)
            return f"/developers/{quote(actor.username, safe='')}" if relation and relation.follower_id == item.actor_id and relation.following_id == item.recipient_id and actor and actor.status == "active" and profile and profile.visibility == "public" else None
    except HTTPException:
        return None
    return None
