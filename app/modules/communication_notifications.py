from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select, update

from app.core.communication import blocked, communication_limit, page_number, require_feature, require_member
from app.core.communication_notifications import notification_visible_filter, target_path, visible_unread_count
from app.core.models import DirectConversationParticipant, DirectMessage, Notification, utcnow
from app.core.security import require_csrf
from app.core.web import render


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    @router.get("/notifications")
    def listing(request: Request):
        require_feature(settings, "notifications_enabled")
        with factory() as db:
            user = require_member(request, db, settings)
            page = page_number(request)
            total = db.scalar(select(func.count(Notification.id)).where(notification_visible_filter(user.id, settings.collaboration_enabled))) or 0
            items = db.scalars(select(Notification).where(notification_visible_filter(user.id, settings.collaboration_enabled)).order_by(Notification.id.desc()).limit(20).offset((page - 1) * 20)).all()
            visible = [(item, target_path(db, item, user, settings)) for item in items]
            visible = [(item, path) for item, path in visible if path]
            unread = visible_unread_count(db, user.id, settings.collaboration_enabled)
            return render(templates, request, settings, db, "communication_notifications.html", {"items": visible, "unread": unread, "page": page, "total": total})

    @router.post("/notifications/{notification_id}/read")
    async def read(request: Request, notification_id: int):
        require_feature(settings, "notifications_enabled")
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = require_member(request, db, settings)
            item = db.scalar(select(Notification).where(Notification.id == notification_id, notification_visible_filter(user.id, settings.collaboration_enabled)).with_for_update())
            if item is None:
                raise HTTPException(404, "not_found")
            item.read_at = item.read_at or utcnow()
        return RedirectResponse("/notifications", 303)

    @router.post("/notifications/read-all")
    async def read_all(request: Request):
        require_feature(settings, "notifications_enabled")
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = require_member(request, db, settings)
            db.execute(update(Notification).where(notification_visible_filter(user.id, settings.collaboration_enabled), Notification.read_at.is_(None)).values(read_at=utcnow()))
        return RedirectResponse("/notifications", 303)

    @router.get("/communication/unread")
    def counts(request: Request):
        require_feature(settings)
        from fastapi.responses import JSONResponse
        with factory.begin() as db:
            user = require_member(request, db, settings)
            communication_limit(db, "poll", user.id, 60, 60)
            notifications = visible_unread_count(db, user.id, settings.collaboration_enabled) if settings.notifications_enabled else 0
            messages = db.scalar(select(func.count(DirectMessage.id)).join(DirectConversationParticipant, DirectConversationParticipant.conversation_id == DirectMessage.conversation_id).where(DirectConversationParticipant.user_id == user.id, DirectMessage.sender_id != user.id, DirectMessage.id > func.coalesce(DirectConversationParticipant.last_read_message_id, 0))) if settings.direct_messages_enabled else 0
            return JSONResponse({"notifications": notifications or 0, "messages": messages or 0}, headers={"Cache-Control": "private, no-store"})

    return router
