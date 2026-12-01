from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.core.collaboration import can_manage, responsible_user
from app.core.communication import blocked, bounded_text, communication_limit, page_number, project_access, require_feature, require_member, require_project_writable
from app.core.communication_notifications import notify
from app.core.models import DiscussionReply, Project, ProjectDiscussion, User, utcnow
from app.core.releases import render_notes
from app.core.security import require_csrf
from app.core.web import current_user, render


CATEGORIES = {"general", "question", "feedback", "idea", "announcement"}


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def context(db, request, username, slug):
        viewer, _ = current_user(request, db, settings)
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            raise HTTPException(404, "not_found")
        project = db.scalar(select(Project).options(selectinload(Project.owner).selectinload(User.profile)).where(Project.owner_id == user.id, Project.slug == slug))
        if project is None:
            raise HTTPException(404, "not_found")
        project = project_access(db, project.id, viewer, settings, request.method == "POST")
        if request.method == "POST":
            require_project_writable(project)
        return project, viewer

    def thread(db, project, discussion_id, lock=False):
        query = select(ProjectDiscussion).where(ProjectDiscussion.id == discussion_id, ProjectDiscussion.project_id == project.id, ProjectDiscussion.deleted_at.is_(None))
        discussion = db.scalar(query.with_for_update() if lock else query)
        if discussion is None:
            raise HTTPException(404, "not_found")
        return discussion

    def base(username, slug):
        return f"/projects/{username}/{slug}/discussions"

    @router.get("/projects/{username}/{slug}/discussions")
    def listing(request: Request, username: str, slug: str):
        require_feature(settings, "discussions_enabled")
        with factory() as db:
            project, viewer = context(db, request, username, slug)
            page = page_number(request)
            category = request.query_params.get("category", "")
            query = select(ProjectDiscussion).where(ProjectDiscussion.project_id == project.id, ProjectDiscussion.deleted_at.is_(None), ProjectDiscussion.hidden.is_(False), ProjectDiscussion.moderation_hidden.is_(False))
            if category in CATEGORIES:
                query = query.where(ProjectDiscussion.category == category)
            total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
            items = db.scalars(query.order_by(ProjectDiscussion.pinned.desc(), ProjectDiscussion.last_activity_at.desc(), ProjectDiscussion.id.desc()).limit(20).offset((page - 1) * 20)).all()
            author_ids = {item.author_id for item in items}
            users = {user.id: user for user in db.scalars(select(User).where(User.id.in_(author_ids))).all()} if author_ids else {}
            authors = {item.id: users[item.author_id] for item in items}
            return render(templates, request, settings, db, "communication_discussions.html", {"project": project, "items": items, "authors": authors, "page": page, "total": total, "category": category, "viewer": viewer, "discussion_base": base(username, slug)})

    @router.post("/projects/{username}/{slug}/discussions/create")
    async def create(request: Request, username: str, slug: str):
        require_feature(settings, "discussions_enabled")
        form = await request.form()
        require_csrf(request, form)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            require_project_writable(project)
            if not project.discussions_enabled:
                raise HTTPException(409, "communication_disabled")
            category = str(form.get("category", ""))
            if category not in CATEGORIES or category == "announcement" and not can_manage(db,settings,project,user.id,True):
                raise HTTPException(403, "forbidden")
            title = bounded_text(form.get("title"), settings.discussion_title_max_length)
            body = bounded_text(form.get("body"), settings.discussion_body_max_length)
            communication_limit(db, "discussion", user.id, 5, 600)
            item = ProjectDiscussion(project_id=project.id, author_id=user.id, category=category, title=title, body=body)
            db.add(item)
            db.flush()
            item_id = item.id
            notify(db, settings, responsible_user(db,project), user.id, "discussion", item.id)
        return RedirectResponse(f"{base(username, slug)}/{item_id}", 303)

    @router.get("/projects/{username}/{slug}/discussions/{discussion_id}")
    def detail(request: Request, username: str, slug: str, discussion_id: int):
        require_feature(settings, "discussions_enabled")
        with factory() as db:
            project, viewer = context(db, request, username, slug)
            item = thread(db, project, discussion_id)
            if item.moderation_hidden or item.hidden and (viewer is None or viewer.id != item.author_id and not can_manage(db,settings,project,viewer.id)):
                raise HTTPException(404, "not_found")
            page = page_number(request)
            replies = db.scalars(select(DiscussionReply).where(DiscussionReply.discussion_id == item.id).order_by(DiscussionReply.id).limit(20).offset((page - 1) * 20)).all()
            total = db.scalar(select(func.count(DiscussionReply.id)).where(DiscussionReply.discussion_id == item.id)) or 0
            authors = {user.id: user for user in db.scalars(select(User).where(User.id.in_({item.author_id, *(reply.author_id for reply in replies)}))).all()}
            return render(templates, request, settings, db, "communication_discussion_detail.html", {"project": project, "item": item, "replies": replies, "authors": authors, "page": page, "total": total, "viewer": viewer, "discussion_base": base(username, slug), "rendered_body": render_notes(item.body)})

    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/reply")
    async def reply(request: Request, username: str, slug: str, discussion_id: int):
        require_feature(settings, "discussions_enabled")
        form = await request.form()
        require_csrf(request, form)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            require_project_writable(project)
            item = thread(db, project, discussion_id, True)
            if not project.discussions_enabled or item.moderation_hidden or item.hidden and not can_manage(db,settings,project,user.id,True) or item.locked and not can_manage(db,settings,project,user.id,True):
                raise HTTPException(409, "communication_locked")
            if blocked(db, user.id, item.author_id):
                raise HTTPException(403, "forbidden")
            body = bounded_text(form.get("body"), settings.comment_max_length)
            communication_limit(db, "discussion-reply", user.id, 10, 60)
            reply = DiscussionReply(discussion_id=item.id, author_id=user.id, body=body)
            db.add(reply)
            db.flush()
            notify(db, settings, item.author_id, user.id, "discussion_reply", reply.id)
            item.last_activity_at = utcnow()
        return RedirectResponse(f"{base(username, slug)}/{discussion_id}", 303)

    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/edit")
    async def edit(request: Request, username: str, slug: str, discussion_id: int):
        require_feature(settings, "discussions_enabled")
        form = await request.form()
        require_csrf(request, form)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            item = thread(db, project, discussion_id, True)
            if item.author_id != user.id or item.hidden or item.moderation_hidden:
                raise HTTPException(404, "not_found")
            item.title = bounded_text(form.get("title"), settings.discussion_title_max_length)
            item.body = bounded_text(form.get("body"), settings.discussion_body_max_length)
            item.updated_at = utcnow()
        return RedirectResponse(f"{base(username, slug)}/{discussion_id}", 303)

    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/delete")
    async def delete_discussion(request: Request, username: str, slug: str, discussion_id: int):
        require_feature(settings, "discussions_enabled")
        form = await request.form()
        require_csrf(request, form)
        if form.get("confirm") != "delete":
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            item = thread(db, project, discussion_id, True)
            if item.author_id != user.id:
                raise HTTPException(404, "not_found")
            item.deleted_at = utcnow()
            item.body = ""
        return RedirectResponse(base(username, slug), 303)

    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/pin")
    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/unpin")
    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/lock")
    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/unlock")
    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/resolve")
    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/reopen")
    async def manage(request: Request, username: str, slug: str, discussion_id: int):
        require_feature(settings, "discussions_enabled")
        require_csrf(request, await request.form())
        action = request.url.path.rsplit("/", 1)[-1]
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            item = thread(db, project, discussion_id, True)
            if item.moderation_hidden or action in {"pin", "unpin", "lock", "unlock"} and not can_manage(db,settings,project,user.id,True) or action in {"resolve", "reopen"} and (item.category != "question" or user.id != item.author_id and not can_manage(db,settings,project,user.id,True)):
                raise HTTPException(404, "not_found")
            setattr(item, {"pin": "pinned", "unpin": "pinned", "lock": "locked", "unlock": "locked", "resolve": "resolved", "reopen": "resolved"}[action], action in {"pin", "lock", "resolve"})
        return RedirectResponse(f"{base(username, slug)}/{discussion_id}", 303)

    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/replies/{reply_id}/edit")
    async def edit_reply(request: Request, username: str, slug: str, discussion_id: int, reply_id: int):
        require_feature(settings, "discussions_enabled")
        form = await request.form()
        require_csrf(request, form)
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            item = thread(db, project, discussion_id, True)
            reply = db.scalar(select(DiscussionReply).where(DiscussionReply.id == reply_id, DiscussionReply.discussion_id == item.id, DiscussionReply.deleted_at.is_(None)).with_for_update())
            if item.moderation_hidden or reply is None or reply.author_id != user.id or reply.hidden or reply.moderation_hidden:
                raise HTTPException(404, "not_found")
            reply.body = bounded_text(form.get("body"), settings.comment_max_length)
            reply.updated_at = utcnow()
        return RedirectResponse(f"{base(username, slug)}/{discussion_id}", 303)

    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/replies/{reply_id}/delete")
    async def delete_reply(request: Request, username: str, slug: str, discussion_id: int, reply_id: int):
        require_feature(settings, "discussions_enabled")
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            item = thread(db, project, discussion_id, True)
            reply = db.scalar(select(DiscussionReply).where(DiscussionReply.id == reply_id, DiscussionReply.discussion_id == item.id, DiscussionReply.deleted_at.is_(None)))
            if reply is None or reply.author_id != user.id:
                raise HTTPException(404, "not_found")
            reply.deleted_at = utcnow()
            reply.body = ""
        return RedirectResponse(f"{base(username, slug)}/{discussion_id}", 303)

    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/hide")
    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/show")
    async def hide_thread(request: Request, username: str, slug: str, discussion_id: int):
        require_feature(settings, "discussions_enabled")
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            if not can_manage(db,settings,project,user.id,True):
                raise HTTPException(404, "not_found")
            item = thread(db, project, discussion_id, True)
            item = db.get(ProjectDiscussion, item.id, with_for_update=True, populate_existing=True)
            if item.moderation_hidden:
                raise HTTPException(409, "moderation_restricted")
            item.hidden = request.url.path.endswith("/hide")
        return RedirectResponse(f"{base(username, slug)}/{discussion_id}", 303)

    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/replies/{reply_id}/hide")
    @router.post("/projects/{username}/{slug}/discussions/{discussion_id}/replies/{reply_id}/show")
    async def hide_reply(request: Request, username: str, slug: str, discussion_id: int, reply_id: int):
        require_feature(settings, "discussions_enabled")
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = require_member(request, db, settings)
            project, _ = context(db, request, username, slug)
            if not can_manage(db,settings,project,user.id,True):
                raise HTTPException(404, "not_found")
            item = thread(db, project, discussion_id, True)
            reply = db.scalar(select(DiscussionReply).where(DiscussionReply.id == reply_id, DiscussionReply.discussion_id == item.id))
            if reply is None:
                raise HTTPException(404, "not_found")
            reply = db.get(DiscussionReply, reply.id, with_for_update=True, populate_existing=True)
            if item.moderation_hidden or reply.moderation_hidden:
                raise HTTPException(409, "moderation_restricted")
            reply.hidden = request.url.path.endswith("/hide")
        return RedirectResponse(f"{base(username, slug)}/{discussion_id}", 303)

    return router
