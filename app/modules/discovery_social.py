from datetime import timedelta

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.core.collaboration import can_manage, public_filter, personal_project_filter
from app.core.models import AuditLog, Category, DeveloperFollow, DeveloperProfile, DeveloperTechnology, Project, ProjectBookmark, ProjectLike, ProjectTechnology, Release, SocialActivity, Technology, User, UserProfile, utcnow
from app.core.security import limit_request, require_csrf
from app.core.communication_notifications import notify
from app.core.communication import blocked
from app.core.web import CATALOG, current_user, has_permission, locale_for, render


def search_term(request):
    term = request.query_params.get("q", "").strip()
    if len(term) > 100:
        raise HTTPException(422, "invalid_input")
    return term


def like_pattern(term):
    return "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def page_values(request):
    try:
        page = int(request.query_params.get("page", "1"))
        size = int(request.query_params.get("size", "20"))
    except ValueError as exc:
        raise HTTPException(422, "invalid_input") from exc
    if page < 1 or page > 10000 or size < 1 or size > 50:
        raise HTTPException(422, "invalid_input")
    return page, size


def public_developers():
    return select(DeveloperProfile).join(User, User.id == DeveloperProfile.user_id).join(UserProfile, UserProfile.user_id == User.id).where(DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False), User.status == "active")


def public_projects():
    return select(Project).join(User, User.id == Project.owner_id).where(public_filter())


def developer_search(query, term):
    if not term:
        return query
    pattern = like_pattern(term)
    tech = select(DeveloperTechnology.user_id).join(Technology).where(DeveloperTechnology.user_id == DeveloperProfile.user_id, Technology.name.like(pattern, escape="\\")).exists()
    return query.where(or_(User.username.like(pattern, escape="\\"), UserProfile.display_name.like(pattern, escape="\\"), UserProfile.bio.like(pattern, escape="\\"), DeveloperProfile.headline.like(pattern, escape="\\"), tech))


def project_search(query, term):
    if not term:
        return query
    pattern = like_pattern(term)
    tech = select(ProjectTechnology.project_id).join(Technology).where(ProjectTechnology.project_id == Project.id, Technology.name.like(pattern, escape="\\")).exists()
    category = select(Category.id).where(Category.id == Project.category_id, Category.name.like(pattern, escape="\\")).exists()
    return query.where(or_(Project.name.like(pattern, escape="\\"), Project.summary.like(pattern, escape="\\"), Project.description.like(pattern, escape="\\"), category, tech))


def project_like_counts():
    return select(ProjectLike.project_id.label("project_id"), func.count(ProjectLike.id).label("count")).join(User, User.id == ProjectLike.user_id).where(User.status == "active").group_by(ProjectLike.project_id).subquery()


def follower_counts():
    return select(DeveloperFollow.following_id.label("user_id"), func.count(DeveloperFollow.id).label("count")).join(User, User.id == DeveloperFollow.follower_id).join(DeveloperProfile, DeveloperProfile.user_id == User.id).where(User.status == "active", DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False)).group_by(DeveloperFollow.following_id).subquery()


def record_activity(db, actor_id, project_id, event_type):
    if event_type == "project.updated":
        recent = db.scalar(select(SocialActivity.id).where(SocialActivity.project_id == project_id, SocialActivity.event_type == event_type, SocialActivity.created_at >= utcnow() - timedelta(minutes=10)).order_by(SocialActivity.id.desc()).limit(1))
        if recent:
            return
    db.add(SocialActivity(actor_id=actor_id, project_id=project_id, event_type=event_type))


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def member(request, db):
        user, _ = current_user(request, db, settings)
        if user is None:
            raise HTTPException(401, "login_required")
        return user

    def page(request, db, template, extra):
        context = dict(extra)
        viewer, _ = current_user(request, db, settings)
        ids = [item.id for item in context.get("projects", [])]
        if viewer and ids:
            context["liked_ids"] = set(db.scalars(select(ProjectLike.project_id).where(ProjectLike.user_id == viewer.id, ProjectLike.project_id.in_(ids))).all())
            context["bookmarked_ids"] = set(db.scalars(select(ProjectBookmark.project_id).where(ProjectBookmark.user_id == viewer.id, ProjectBookmark.project_id.in_(ids))).all())
        response = render(templates, request, settings, db, template, context)
        if request.url.path.startswith(("/dashboard", "/admin")):
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    @router.get("/discover")
    def discover(request: Request):
        with factory() as db:
            term = search_term(request)
            kind = request.query_params.get("type", "all")
            if kind not in {"all", "projects", "developers"}:
                kind = "all"
            pquery = project_search(public_projects(), term)
            dquery = developer_search(public_developers(), term)
            ptotal = db.scalar(select(func.count()).select_from(pquery.with_only_columns(Project.id).order_by().subquery())) or 0
            dtotal = db.scalar(select(func.count()).select_from(dquery.with_only_columns(DeveloperProfile.user_id).order_by().subquery())) or 0
            page_no, size = page_values(request)
            limit = 5 if kind == "all" else size
            offset = 0 if kind == "all" else (page_no - 1) * size
            projects = db.scalars(pquery.options(selectinload(Project.owner).selectinload(User.profile), selectinload(Project.category)).order_by(Project.published_at.desc(), Project.id.desc()).limit(limit if kind != "developers" else 0).offset(offset)).all()
            developers = db.scalars(dquery.options(selectinload(DeveloperProfile.user).selectinload(User.profile)).order_by(DeveloperProfile.updated_at.desc(), DeveloperProfile.user_id.desc()).limit(limit if kind != "projects" else 0).offset(offset)).all()
            ids = [item.id for item in projects]
            techs = {item_id: [] for item_id in ids}
            like_counts = dict(db.execute(select(ProjectLike.project_id, func.count(ProjectLike.id)).join(User, User.id == ProjectLike.user_id).where(ProjectLike.project_id.in_(ids), User.status == "active").group_by(ProjectLike.project_id)).all()) if ids else {}
            if ids:
                for item_id, tech in db.execute(select(ProjectTechnology.project_id, Technology).join(Technology).where(ProjectTechnology.project_id.in_(ids))).all():
                    techs[item_id].append(tech)
            viewer, _ = current_user(request, db, settings)
            words = CATALOG[locale_for(request, settings, viewer)]
            return page(request, db, "discover.html", {"term": term, "kind": kind, "projects": projects, "developers": developers, "project_technologies": techs, "like_counts": like_counts, "category_name": lambda category: words.get(f"category_{category.slug.replace('-', '_')}", category.name), "project_total": ptotal, "developer_total": dtotal, "page": page_no, "page_size": size, "total": ptotal if kind == "projects" else dtotal if kind == "developers" else 0, "page_title": words["discover"]})

    @router.post("/developers/{username}/follow")
    @router.post("/developers/{username}/unfollow")
    async def follow(request: Request, username: str):
        form = await request.form()
        require_csrf(request, form)
        adding = request.url.path.endswith("/follow")
        try:
            with factory.begin() as db:
                user = member(request, db)
                limit_request(db, f"social:{user.id}", 90, 3600)
                target = db.scalar(public_developers().where(User.username == username))
                if target is None or target.user_id == user.id or adding and blocked(db, user.id, target.user_id):
                    raise HTTPException(404, "not_found")
                if adding:
                    relation = DeveloperFollow(follower_id=user.id, following_id=target.user_id)
                    db.add(relation)
                    if settings.communication_enabled and settings.notifications_enabled:
                        db.flush()
                        notify(db, settings, target.user_id, user.id, "follow", relation.id)
                else:
                    db.execute(delete(DeveloperFollow).where(DeveloperFollow.follower_id == user.id, DeveloperFollow.following_id == target.user_id))
        except IntegrityError:
            if not adding:
                raise
            with factory() as db:
                user = member(request, db)
                target = db.scalar(public_developers().where(User.username == username))
                if target is None or db.scalar(select(DeveloperFollow.id).where(DeveloperFollow.follower_id == user.id, DeveloperFollow.following_id == target.user_id)) is None:
                    raise
        return RedirectResponse(f"/developers/{username}", 303)

    @router.get("/developers/{username}/{section}")
    def public_connections(request: Request, username: str, section: str):
        if section not in {"followers", "following"}:
            raise HTTPException(404, "not_found")
        with factory() as db:
            owner = db.scalar(public_developers().where(User.username == username))
            if owner is None:
                raise HTTPException(404, "not_found")
            relation = DeveloperFollow.follower_id == DeveloperProfile.user_id if section == "followers" else DeveloperFollow.following_id == DeveloperProfile.user_id
            mine = DeveloperFollow.following_id == owner.user_id if section == "followers" else DeveloperFollow.follower_id == owner.user_id
            query = public_developers().join(DeveloperFollow, relation).where(mine)
            total = db.scalar(select(func.count()).select_from(query.with_only_columns(DeveloperProfile.user_id).order_by().subquery())) or 0
            page_no, size = page_values(request)
            profiles = db.scalars(query.options(selectinload(DeveloperProfile.user).selectinload(User.profile)).order_by(DeveloperFollow.created_at.desc(), DeveloperProfile.user_id.desc()).limit(size).offset((page_no - 1) * size)).all()
            return page(request, db, "social_connections.html", {"profiles": profiles, "section": section, "owner": owner, "total": total, "page": page_no, "page_size": size})

    @router.post("/projects/{project_id}/like")
    @router.post("/projects/{project_id}/unlike")
    @router.post("/projects/{project_id}/bookmark")
    @router.post("/projects/{project_id}/unbookmark")
    async def project_action(request: Request, project_id: int):
        form = await request.form()
        require_csrf(request, form)
        action = request.url.path.rsplit("/", 1)[-1]
        model = ProjectLike if action in {"like", "unlike"} else ProjectBookmark
        adding = action in {"like", "bookmark"}
        try:
            with factory.begin() as db:
                user = member(request, db)
                limit_request(db, f"social:{user.id}", 90, 3600)
                project = db.scalar(public_projects().where(Project.id == project_id))
                if project is None or (action == "like" and can_manage(db,settings,project,user.id)):
                    raise HTTPException(404, "not_found")
                if adding:
                    db.add(model(user_id=user.id, project_id=project.id))
                else:
                    db.execute(delete(model).where(model.user_id == user.id, model.project_id == project.id))
                destination = f"/projects/{project.owner.username}/{project.slug}"
        except IntegrityError:
            if not adding:
                raise
            with factory() as db:
                user = member(request, db)
                project = db.scalar(public_projects().where(Project.id == project_id).options(selectinload(Project.owner)))
                if project is None or db.scalar(select(model.id).where(model.user_id == user.id, model.project_id == project_id)) is None:
                    raise
                destination = f"/projects/{project.owner.username}/{project.slug}"
        return RedirectResponse(destination, 303)

    @router.get("/dashboard/social/{section}")
    def personal(request: Request, section: str):
        if section not in {"feed", "following", "followers", "likes", "bookmarks"}:
            raise HTTPException(404, "not_found")
        with factory() as db:
            user = member(request, db)
            page_no, size = page_values(request)
            profiles = []
            projects = []
            activities = []
            project_technologies = {}
            like_counts = {}
            if section in {"following", "followers"}:
                relation = DeveloperFollow.following_id == DeveloperProfile.user_id if section == "following" else DeveloperFollow.follower_id == DeveloperProfile.user_id
                mine = DeveloperFollow.follower_id == user.id if section == "following" else DeveloperFollow.following_id == user.id
                query = public_developers().join(DeveloperFollow, relation).where(mine)
                total = db.scalar(select(func.count()).select_from(query.with_only_columns(DeveloperProfile.user_id).order_by().subquery())) or 0
                profiles = db.scalars(query.options(selectinload(DeveloperProfile.user).selectinload(User.profile)).order_by(DeveloperFollow.created_at.desc(), DeveloperProfile.user_id.desc()).limit(size).offset((page_no - 1) * size)).all()
            elif section in {"likes", "bookmarks"}:
                model = ProjectLike if section == "likes" else ProjectBookmark
                query = public_projects().join(model, model.project_id == Project.id).where(model.user_id == user.id)
                total = db.scalar(select(func.count()).select_from(query.with_only_columns(Project.id).order_by().subquery())) or 0
                projects = db.scalars(query.options(selectinload(Project.owner).selectinload(User.profile), selectinload(Project.category)).order_by(model.created_at.desc(), Project.id.desc()).limit(size).offset((page_no - 1) * size)).all()
                ids = [item.id for item in projects]
                project_technologies = {item_id: [] for item_id in ids}
                if ids:
                    for item_id, technology in db.execute(select(ProjectTechnology.project_id, Technology).join(Technology).where(ProjectTechnology.project_id.in_(ids))).all():
                        project_technologies[item_id].append(technology)
                    like_counts = dict(db.execute(select(ProjectLike.project_id, func.count(ProjectLike.id)).join(User, User.id == ProjectLike.user_id).where(ProjectLike.project_id.in_(ids), User.status == "active").group_by(ProjectLike.project_id)).all())
            else:
                query = select(SocialActivity, Project, User).join(Project, Project.id == SocialActivity.project_id).join(User, User.id == SocialActivity.actor_id).join(DeveloperProfile, DeveloperProfile.user_id == User.id).join(DeveloperFollow, DeveloperFollow.following_id == User.id).outerjoin(Release, Release.id == SocialActivity.release_id).where(DeveloperFollow.follower_id == user.id, public_filter(), personal_project_filter(User.id), User.status == "active", DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False), or_(SocialActivity.release_id.is_(None), (Release.status.in_(("published", "archived"))) & (Release.visibility == "public") & (Release.restricted.is_(False))))
                total = db.scalar(select(func.count()).select_from(query.with_only_columns(SocialActivity.id).order_by().subquery())) or 0
                activities = db.execute(query.order_by(SocialActivity.created_at.desc(), SocialActivity.id.desc()).limit(size).offset((page_no - 1) * size)).all()
            words = CATALOG[locale_for(request, settings, user)]
            titles = {"feed": words["activity_feed"], "following": words["following"], "followers": words["followers"], "likes": words["liked_projects"], "bookmarks": words["bookmarks"]}
            empty = {
                "feed": (words["no_activity"], "/developers", words["explore_developers"]),
                "following": (words["no_following"], "/developers", words["explore_developers"]),
                "followers": (words["no_followers"], None, None),
                "likes": (words["no_liked_projects"], "/projects", words["explore_projects"]),
                "bookmarks": (words["no_bookmarks"], "/projects", words["explore_projects"]),
            }[section]
            return page(request, db, "social_personal.html", {"section": section, "profiles": profiles, "projects": projects, "project_technologies": project_technologies, "like_counts": like_counts, "category_name": lambda category: words.get(f"category_{category.slug.replace('-', '_')}", category.name), "activities": activities, "page": page_no, "page_size": size, "total": total, "page_title": titles[section], "empty_message": empty[0], "empty_link": empty[1], "empty_link_label": empty[2]})

    @router.get("/admin/social")
    def admin_social(request: Request):
        with factory() as db:
            user = member(request, db)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "social.read"):
                raise HTTPException(403, "forbidden")
            section = request.query_params.get("section", "activities")
            if section not in {"activities", "follows", "likes"}:
                section = "activities"
            model = {"activities": SocialActivity, "follows": DeveloperFollow, "likes": ProjectLike}[section]
            term = search_term(request)
            page_no, size = page_values(request)
            query = select(model)
            if section == "activities":
                query = query.join(Project, Project.id == model.project_id).join(User, User.id == Project.owner_id).outerjoin(Release, Release.id == SocialActivity.release_id).where(public_filter(), or_(SocialActivity.release_id.is_(None), (Release.status.in_(("published", "archived"))) & (Release.visibility == "public") & (Release.restricted.is_(False))))
            if term:
                pattern = like_pattern(term)
                if section == "follows":
                    query = query.join(User, User.id == model.follower_id).where(User.username.like(pattern, escape="\\"))
                elif section == "activities":
                    query = query.where(Project.name.like(pattern, escape="\\"))
                else:
                    query = query.join(Project, Project.id == model.project_id).where(Project.name.like(pattern, escape="\\"))
            total = db.scalar(select(func.count()).select_from(query.with_only_columns(model.id).order_by().subquery())) or 0
            items = db.scalars(query.order_by(model.created_at.desc(), model.id.desc()).limit(size).offset((page_no - 1) * size)).all()
            counts = {name: db.scalar(select(func.count(item.id))) or 0 for name, item in (("follows", DeveloperFollow), ("likes", ProjectLike), ("bookmarks", ProjectBookmark), ("activities", SocialActivity))}
            permissions = {name: has_permission(db, user.id, name) for name in ("users.read", "roles.read", "audit.read", "catalog.read", "content.read", "social.read", "social.manage")}
            return page(request, db, "social_admin.html", {"admin_section": "social", "admin_permissions": permissions, "section": section, "items": items, "counts": counts, "total": total, "page": page_no, "page_size": size, "term": term})

    @router.post("/admin/social/{section}/{item_id}/remove")
    async def admin_remove(request: Request, section: str, item_id: int):
        if section not in {"follows", "likes"}:
            raise HTTPException(404, "not_found")
        form = await request.form()
        require_csrf(request, form)
        if str(form.get("confirm", "")) != "remove":
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            user = member(request, db)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "social.manage"):
                raise HTTPException(403, "forbidden")
            model = DeveloperFollow if section == "follows" else ProjectLike
            item = db.get(model, item_id)
            if item is None:
                raise HTTPException(404, "not_found")
            db.delete(item)
            db.add(AuditLog(actor_id=user.id, action=f"social.{section}.removed", target_type=section, target_id=item_id))
        return RedirectResponse(f"/admin/social?section={section}", 303)

    return router
