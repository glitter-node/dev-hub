import hashlib
import hmac
import secrets

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert

from app.core.communication import bounded_text, communication_limit, message_allowed, page_number, require_feature, require_member, require_participant
from app.core.communication_notifications import notify
from app.core.models import DirectConversation, DirectConversationParticipant, DirectMessage, User, utcnow
from app.core.security import require_csrf
from app.core.web import render


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def read_token(request, conversation_id, user_id, last_seen):
        value = f"{conversation_id}:{user_id}:{last_seen}:{request.cookies.get(settings.session_cookie_name, '')}"
        return hmac.new(settings.secret_key.get_secret_value().encode(), value.encode(), hashlib.sha256).hexdigest()

    @router.get("/messages")
    def inbox(request: Request):
        require_feature(settings, "direct_messages_enabled")
        with factory() as db:
            user = require_member(request, db, settings)
            page = page_number(request)
            query = select(DirectConversationParticipant, DirectConversation).join(DirectConversation, DirectConversation.id == DirectConversationParticipant.conversation_id).where(DirectConversationParticipant.user_id == user.id)
            total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
            rows = db.execute(query.order_by(DirectConversation.last_message_at.desc(), DirectConversation.id.desc()).limit(20).offset((page - 1) * 20)).all()
            peer_ids = {row.DirectConversation.higher_user_id if row.DirectConversation.lower_user_id == user.id else row.DirectConversation.lower_user_id for row in rows}
            peers = {item.id: item for item in db.scalars(select(User).where(User.id.in_(peer_ids))).all()} if peer_ids else {}
            conversation_ids = [row.DirectConversation.id for row in rows]
            unread = dict(db.execute(select(DirectMessage.conversation_id, func.count(DirectMessage.id)).join(DirectConversationParticipant, DirectConversationParticipant.conversation_id == DirectMessage.conversation_id).where(DirectConversationParticipant.user_id == user.id, DirectMessage.conversation_id.in_(conversation_ids), DirectMessage.sender_id != user.id, DirectMessage.id > func.coalesce(DirectConversationParticipant.last_read_message_id, 0)).group_by(DirectMessage.conversation_id)).all()) if conversation_ids else {}
            return render(templates, request, settings, db, "communication_inbox.html", {"rows": rows, "peers": peers, "unread": unread, "page": page, "total": total})

    @router.post("/messages/start")
    async def start(request: Request):
        require_feature(settings, "direct_messages_enabled")
        form = await request.form()
        require_csrf(request, form)
        username = bounded_text(form.get("username"), 40)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            recipient = db.scalar(select(User).where(User.username == username, User.status == "active"))
            if recipient is None:
                raise HTTPException(404, "not_found")
            if recipient.id == user.id:
                raise HTTPException(422, "invalid_input")
            if not message_allowed(db, user.id, recipient.id):
                raise HTTPException(404, "not_found")
            pair = sorted((user.id, recipient.id))
            communication_limit(db, "conversation", user.id, 10, 3600)
            statement = insert(DirectConversation).values(lower_user_id=pair[0], higher_user_id=pair[1], created_at=utcnow())
            db.execute(statement.on_duplicate_key_update(id=DirectConversation.id))
            conversation = db.scalar(select(DirectConversation).where(DirectConversation.lower_user_id == pair[0], DirectConversation.higher_user_id == pair[1]))
            for member_id in pair:
                participant = insert(DirectConversationParticipant).values(conversation_id=conversation.id, user_id=member_id, archived=False)
                db.execute(participant.on_duplicate_key_update(user_id=DirectConversationParticipant.user_id))
            conversation_id = conversation.id
        return RedirectResponse(f"/messages/{conversation_id}", 303)

    @router.get("/messages/{conversation_id}")
    def detail(request: Request, conversation_id: int):
        require_feature(settings, "direct_messages_enabled")
        with factory() as db:
            user = require_member(request, db, settings)
            participant = require_participant(db, conversation_id, user)
            conversation = db.get(DirectConversation, conversation_id)
            peer_id = conversation.higher_user_id if user.id == conversation.lower_user_id else conversation.lower_user_id
            peer = db.get(User, peer_id)
            page = page_number(request)
            total = db.scalar(select(func.count(DirectMessage.id)).where(DirectMessage.conversation_id == conversation_id)) or 0
            messages = db.scalars(select(DirectMessage).where(DirectMessage.conversation_id == conversation_id).order_by(DirectMessage.id.desc()).limit(50).offset((page - 1) * 50)).all()
            last_seen = max((item.id for item in messages), default=0)
            return render(templates, request, settings, db, "communication_conversation.html", {"conversation": conversation, "participant": participant, "peer": peer, "messages": list(reversed(messages)), "last_seen": last_seen, "read_token": read_token(request, conversation_id, user.id, last_seen), "page": page, "total": total})

    @router.post("/messages/{conversation_id}/send")
    async def send(request: Request, conversation_id: int):
        require_feature(settings, "direct_messages_enabled")
        form = await request.form()
        require_csrf(request, form)
        body = bounded_text(form.get("body"), settings.direct_message_max_length)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            require_participant(db, conversation_id, user)
            conversation = db.scalar(select(DirectConversation).where(DirectConversation.id == conversation_id).with_for_update())
            peer_id = conversation.higher_user_id if user.id == conversation.lower_user_id else conversation.lower_user_id
            if not message_allowed(db, user.id, peer_id):
                raise HTTPException(403, "forbidden")
            communication_limit(db, "message", user.id, 20, 60)
            message = DirectMessage(conversation_id=conversation_id, sender_id=user.id, body=body)
            db.add(message)
            db.flush()
            notify(db, settings, peer_id, user.id, "message", message.id)
            conversation.last_message_at = utcnow()
        return RedirectResponse(f"/messages/{conversation_id}", 303)

    @router.get("/messages/{conversation_id}/updates")
    def updates(request: Request, conversation_id: int):
        require_feature(settings, "direct_messages_enabled")
        raw = request.query_params.get("after", "0")
        if not raw.isdigit() or len(raw) > 19 or int(raw) > 9223372036854775807:
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            user = require_member(request, db, settings)
            require_participant(db, conversation_id, user)
            communication_limit(db, "poll", user.id, 60, 60)
            messages = db.scalars(select(DirectMessage).where(DirectMessage.conversation_id == conversation_id, DirectMessage.id > int(raw)).order_by(DirectMessage.id).limit(50)).all()
            last_id = messages[-1].id if messages else None
            return JSONResponse({"messages": [{"id": message.id, "sender_id": message.sender_id, "body": message.body, "created_at": message.created_at.isoformat() if message.created_at else ""} for message in messages], "last_seen": last_id, "read_token": read_token(request, conversation_id, user.id, last_id) if last_id else None}, headers={"Cache-Control": "private, no-store"})

    @router.post("/messages/{conversation_id}/read")
    async def mark_read(request: Request, conversation_id: int):
        require_feature(settings, "direct_messages_enabled")
        form = await request.form()
        require_csrf(request, form)
        raw = str(form.get("last_seen", ""))
        if not raw.isdigit() or len(raw) > 19 or int(raw) > 9223372036854775807:
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            user = require_member(request, db, settings)
            participant = db.scalar(select(DirectConversationParticipant).where(DirectConversationParticipant.conversation_id == conversation_id, DirectConversationParticipant.user_id == user.id).with_for_update())
            if participant is None:
                raise HTTPException(404, "not_found")
            seen = int(raw)
            if not secrets.compare_digest(str(form.get("read_token", "")), read_token(request, conversation_id, user.id, seen)):
                raise HTTPException(400, "invalid_input")
            if seen and db.scalar(select(DirectMessage.id).where(DirectMessage.id == seen, DirectMessage.conversation_id == conversation_id)) is None:
                raise HTTPException(404, "not_found")
            participant.last_read_message_id = max(participant.last_read_message_id or 0, seen)
        return RedirectResponse(f"/messages/{conversation_id}", 303)

    @router.post("/messages/{conversation_id}/archive")
    @router.post("/messages/{conversation_id}/unarchive")
    async def archive(request: Request, conversation_id: int):
        require_feature(settings, "direct_messages_enabled")
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = require_member(request, db, settings)
            participant = db.scalar(select(DirectConversationParticipant).where(DirectConversationParticipant.conversation_id == conversation_id, DirectConversationParticipant.user_id == user.id).with_for_update())
            if participant is None:
                raise HTTPException(404, "not_found")
            participant.archived = request.url.path.endswith("/archive") and not request.url.path.endswith("/unarchive")
        return RedirectResponse(f"/messages/{conversation_id}", 303)

    return router
