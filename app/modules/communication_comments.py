from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select

from app.core.collaboration import can_manage, responsible_user
from app.core.communication import blocked, bounded_text, communication_limit, page_number, project_access, release_access, require_feature, require_member, require_project_writable
from app.core.communication_notifications import notify
from app.core.models import ProjectComment, ReleaseComment, User, utcnow
from app.core.security import require_csrf
from app.core.web import current_user, render


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def scope(db, request, kind, parent_id, write=False):
        if kind not in {"projects", "releases"}:
            raise HTTPException(404, "not_found")
        require_feature(settings, "project_comments_enabled" if kind == "projects" else "release_comments_enabled")
        viewer, _ = current_user(request, db, settings)
        if kind == "projects":
            project = project_access(db, parent_id, viewer, settings, write)
            release = None
            model = ProjectComment
            parent_column = ProjectComment.project_id
            enabled = project.project_comments_enabled
        else:
            project, release = release_access(db, parent_id, viewer, write, settings)
            model = ReleaseComment
            parent_column = ReleaseComment.release_id
            enabled = project.release_comments_enabled
        if write:
            require_project_writable(project)
            if not enabled:
                raise HTTPException(409, "communication_disabled")
        return project, release, viewer, model, parent_column

    def path(kind, parent_id):
        return f"/communication/{kind}/{parent_id}/comments"

    def comment(db, model, column, parent_id, comment_id):
        item = db.scalar(select(model).where(model.id == comment_id, column == parent_id).with_for_update())
        if item is None:
            raise HTTPException(404, "not_found")
        return item

    @router.get("/communication/projects/{parent_id}/comments")
    @router.get("/communication/releases/{parent_id}/comments")
    def listing(request: Request, parent_id: int):
        kind = request.url.path.split("/")[2]
        with factory() as db:
            project, release, viewer, model, column = scope(db, request, kind, parent_id)
            page = page_number(request)
            roots = db.scalars(select(model).where(column == parent_id, model.root_id.is_(None)).order_by(model.id.desc()).limit(20).offset((page - 1) * 20)).all()
            total = db.scalar(select(func.count(model.id)).where(column == parent_id, model.root_id.is_(None))) or 0
            root_ids = [item.id for item in roots]
            raw_reply_page = request.query_params.get("reply_page", "1")
            reply_page = min(int(raw_reply_page), 10000) if raw_reply_page.isdigit() and len(raw_reply_page) <= 6 and int(raw_reply_page) > 0 else 1
            reply_total = (db.scalar(select(func.count(model.id)).where(column == parent_id, model.root_id.in_(root_ids))) or 0) if root_ids else 0
            replies = db.scalars(select(model).where(column == parent_id, model.root_id.in_(root_ids)).order_by(model.id).limit(100).offset((reply_page - 1) * 100)).all() if root_ids else []
            reply_map = {item.id: [] for item in roots}
            for reply in replies:
                reply_map[reply.root_id].append(reply)
            author_ids = {item.author_id for item in roots + replies}
            authors = {user.id: user for user in db.scalars(select(User).where(User.id.in_(author_ids))).all()} if author_ids else {}
            return render(templates, request, settings, db, "communication_comments.html", {"project": project, "release": release, "kind": kind, "parent_id": parent_id, "roots": roots, "reply_map": reply_map, "authors": authors, "viewer": viewer, "page": page, "total": total, "reply_page": reply_page, "reply_total": reply_total, "comments_enabled": project.project_comments_enabled if kind == "projects" else project.release_comments_enabled, "comments_path": path(kind, parent_id)})

    @router.post("/communication/projects/{parent_id}/comments/create")
    @router.post("/communication/releases/{parent_id}/comments/create")
    async def create(request: Request, parent_id: int):
        kind = request.url.path.split("/")[2]
        form = await request.form()
        require_csrf(request, form)
        with factory.begin() as db:
            project, release, _, model, column = scope(db, request, kind, parent_id, True)
            user = require_member(request, db, settings)
            body = bounded_text(form.get("body"), settings.comment_max_length)
            root_id = form.get("root_id")
            reply_to_id = form.get("reply_to_id")
            root = None
            target = None
            if root_id or reply_to_id:
                if not str(root_id).isdigit() or not str(reply_to_id).isdigit():
                    raise HTTPException(422, "invalid_input")
                root = comment(db, model, column, parent_id, int(root_id))
                target = comment(db, model, column, parent_id, int(reply_to_id))
                if root.root_id is not None or target.id != root.id and target.root_id != root.id or root.deleted_at is not None or root.hidden or root.moderation_hidden or target.deleted_at is not None or target.hidden or target.moderation_hidden:
                    raise HTTPException(404, "not_found")
                if blocked(db, user.id, target.author_id) or blocked(db, user.id, root.author_id):
                    raise HTTPException(403, "forbidden")
            communication_limit(db, "comment", user.id, 10, 60)
            stamp = utcnow()
            item = model(**{column.key: parent_id}, author_id=user.id, body=body, root_id=root.id if root else None, reply_to_id=target.id if target else None, created_at=stamp, updated_at=stamp)
            db.add(item)
            db.flush()
            recipient_id = target.author_id if target else responsible_user(db,project)
            event = "comment_reply" if target and kind == "projects" else "release_reply" if target else "project_comment" if kind == "projects" else "release_comment"
            notify(db, settings, recipient_id, user.id, event, item.id)
        return RedirectResponse(path(kind, parent_id), 303)

    @router.post("/communication/projects/{parent_id}/comments/{comment_id}/edit")
    @router.post("/communication/releases/{parent_id}/comments/{comment_id}/edit")
    async def edit(request: Request, parent_id: int, comment_id: int):
        kind = request.url.path.split("/")[2]
        form = await request.form()
        require_csrf(request, form)
        with factory.begin() as db:
            _, _, _, model, column = scope(db, request, kind, parent_id, True)
            user = require_member(request, db, settings)
            item = comment(db, model, column, parent_id, comment_id)
            if item.author_id != user.id or item.deleted_at is not None or item.hidden or item.moderation_hidden:
                raise HTTPException(404, "not_found")
            item.body = bounded_text(form.get("body"), settings.comment_max_length)
            item.updated_at = utcnow()
        return RedirectResponse(path(kind, parent_id), 303)

    @router.post("/communication/projects/{parent_id}/comments/{comment_id}/delete")
    @router.post("/communication/releases/{parent_id}/comments/{comment_id}/delete")
    async def delete(request: Request, parent_id: int, comment_id: int):
        kind = request.url.path.split("/")[2]
        require_csrf(request, await request.form())
        with factory.begin() as db:
            _, _, _, model, column = scope(db, request, kind, parent_id, True)
            user = require_member(request, db, settings)
            item = comment(db, model, column, parent_id, comment_id)
            if item.author_id != user.id:
                raise HTTPException(404, "not_found")
            item.body = ""
            item.deleted_at = utcnow()
        return RedirectResponse(path(kind, parent_id), 303)

    @router.post("/communication/projects/{parent_id}/comments/{comment_id}/hide")
    @router.post("/communication/projects/{parent_id}/comments/{comment_id}/show")
    @router.post("/communication/releases/{parent_id}/comments/{comment_id}/hide")
    @router.post("/communication/releases/{parent_id}/comments/{comment_id}/show")
    async def hide(request: Request, parent_id: int, comment_id: int):
        kind = request.url.path.split("/")[2]
        require_csrf(request, await request.form())
        with factory.begin() as db:
            project, _, _, model, column = scope(db, request, kind, parent_id, True)
            user = require_member(request, db, settings)
            if not can_manage(db,settings,project,user.id,True):
                raise HTTPException(404, "not_found")
            item = comment(db, model, column, parent_id, comment_id)
            item = db.get(model, item.id, with_for_update=True, populate_existing=True)
            if item.moderation_hidden:
                raise HTTPException(409, "moderation_restricted")
            item.hidden = request.url.path.endswith("/hide")
        return RedirectResponse(path(kind, parent_id), 303)

    return router
