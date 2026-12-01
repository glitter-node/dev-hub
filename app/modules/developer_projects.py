from app.core.collaboration import record_organization_activity, delegated, can_manage, is_owner, can_view_project, manager_filter, ownership, organization_role, public_filter, personal_project_filter, personal_owner_column
import re
import anyio
from types import SimpleNamespace
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from app.core.file_delivery import PrivateFileResponse
from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile

from app.core.media import clean_retired_media, encode_image, media_path, open_media, read_image_upload, retire_media, used_bytes, write_media
from app.core.models import AuditLog, Category, DeveloperFollow, DeveloperLink, DeveloperProfile, DeveloperTechnology, MediaAsset, Project, ProjectBookmark, ProjectImage, ProjectLike, ProjectTechnology, SocialActivity, Technology, User, UserProfile, utcnow
from app.modules.discovery_social import developer_search, follower_counts, like_pattern, page_values, project_like_counts, project_search, record_activity, search_term
from app.core.security import require_csrf, limit_request
from app.core.models import ProjectComment, Release, Organization, OrganizationMember, OrganizationProject
from app.core.communication import message_allowed
from app.core.releases import latest_releases, public_release_query
from app.modules.release_management import cleanup_keys, remove_project_releases
from app.core.web import CATALOG, current_user, has_permission, locale_for, render

SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{1,98}[a-z0-9])?\Z")
STATUSES = {"planning", "development", "alpha", "beta", "stable", "maintenance", "archived"}
TECHNOLOGY_TYPES = {"programming_language", "framework", "library", "database", "infrastructure", "cloud_devops", "development_tool", "protocol", "other"}
LINK_TYPES = {"website", "github", "gitlab", "linkedin", "blog", "documentation", "other"}


def valid_url(value: object) -> str | None:
    raw = str(value or "")
    if any(ord(char) < 32 or ord(char) == 127 or char == "\\" for char in raw):
        raise HTTPException(422, "invalid_url")
    text = raw.strip()
    if not text:
        return None
    if len(text) > 500 or any(char.isspace() for char in text) or re.search(r"%(?![0-9A-Fa-f]{2})", text):
        raise HTTPException(422, "invalid_url")
    try:
        parsed = urlsplit(text)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or not parsed.netloc or parsed.port == 0:
            raise ValueError("Invalid URL")
    except ValueError as exc:
        raise HTTPException(422, "invalid_url") from exc
    return text


def safe_url(value: object) -> str | None:
    try:
        return valid_url(value)
    except HTTPException:
        return None


def category_label(category: Category, words: dict) -> str:
    key = f"category_{category.slug.replace('-', '_')}"
    return words.get(key, category.name) if category.name == CATALOG["en"].get(key) else category.name


def text_field(form, key: str, limit: int, required: bool = False) -> str:
    value = str(form.get(key, "")).strip()
    if len(value) > limit or (required and not value):
        raise HTTPException(422, "invalid_input")
    return value


def page_number(request: Request) -> int:
    try:
        return max(1, min(int(request.query_params.get("page", "1")), 10000))
    except ValueError:
        return 1


def require_member(request, db, settings) -> User:
    user, _ = current_user(request, db, settings)
    if user is None:
        raise HTTPException(401, "login_required")
    return user


def owned_project(db, project_id: int, user_id: int, settings, lock=False) -> Project:
    query = project_query().where(Project.id == project_id)
    project = db.scalar(query.with_for_update() if lock else query)
    if not can_manage(db, settings, project, user_id, lock):
        raise HTTPException(404, "not_found")
    return project


def project_query(eager=True):
    query = select(Project)
    return query.options(selectinload(Project.owner).selectinload(User.profile), selectinload(Project.category), selectinload(Project.cover_media)) if eager else query


def eager_projects(query):
    return query.options(selectinload(Project.owner).selectinload(User.profile), selectinload(Project.category), selectinload(Project.cover_media))


def technology_map(db, project_ids: list[int]) -> dict[int, list[Technology]]:
    result = {project_id: [] for project_id in project_ids}
    if project_ids:
        rows = db.execute(select(ProjectTechnology.project_id, Technology).join(Technology).where(ProjectTechnology.project_id.in_(project_ids)).order_by(Technology.name, Technology.id)).all()
        for project_id, technology in rows:
            result[project_id].append(technology)
    return result


def likes_map(db, project_ids: list[int]) -> dict[int, int]:
    if not project_ids:
        return {}
    return dict(db.execute(select(ProjectLike.project_id, func.count(ProjectLike.id)).join(User, User.id == ProjectLike.user_id).where(ProjectLike.project_id.in_(project_ids), User.status == "active").group_by(ProjectLike.project_id)).all())


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def render_page(request, db, name, extra=None, status_code=200):
        context = dict(extra or {})
        viewer, _ = current_user(request, db, settings)
        project_ids = [item.id for item in context.get("projects", [])]
        if viewer and project_ids:
            context["liked_ids"] = set(db.scalars(select(ProjectLike.project_id).where(ProjectLike.user_id == viewer.id, ProjectLike.project_id.in_(project_ids))).all())
            context["bookmarked_ids"] = set(db.scalars(select(ProjectBookmark.project_id).where(ProjectBookmark.user_id == viewer.id, ProjectBookmark.project_id.in_(project_ids))).all())
        profile_ids = [item.user_id for item in context.get("profiles", [])]
        if viewer and profile_ids:
            context["followed_ids"] = set(db.scalars(select(DeveloperFollow.following_id).where(DeveloperFollow.follower_id == viewer.id, DeveloperFollow.following_id.in_(profile_ids))).all())
        words = CATALOG[locale_for(request, settings, viewer)]
        context["category_name"] = lambda category: category_label(category, words)
        if request.url.path.startswith(("/developers", "/projects", "/categories", "/technologies")):
            context["canonical_url"] = settings.base_url.rstrip("/") + request.url.path
        if request.url.path.startswith("/admin"):
            context["admin_permissions"] = {permission: bool(viewer and has_permission(db, viewer.id, permission)) for permission in ("users.read", "roles.read", "audit.read", "catalog.read", "catalog.manage", "content.read", "social.read", "social.manage")}
            context["admin_section"] = request.url.path.split("/")[3] if request.url.path.startswith("/admin/catalog/") else request.url.path.split("/")[2]
        response = render(templates, request, settings, db, name, context, status_code)
        if request.url.path.startswith("/dashboard") or request.url.path.startswith("/admin"):
            response.headers["X-Robots-Tag"] = "noindex, nofollow"
        return response

    def public_projects(request, db, base_query=None, heading=None):
        query = base_query if base_query is not None else project_query(False).join(User, Project.owner_id == User.id).where(public_filter())
        term = search_term(request)
        category_slug = request.query_params.get("category", "")
        technology_slugs = [value for value in request.query_params.getlist("technology") if value]
        if len(technology_slugs) > 50 or any(len(value) > 100 for value in technology_slugs):
            raise HTTPException(422, "invalid_input")
        status = request.query_params.get("status", "")
        if term and base_query is None:
            query = project_search(query, term)
        if category_slug and base_query is None:
            query = query.where(Project.category_id == select(Category.id).where(Category.slug == category_slug).scalar_subquery())
        if technology_slugs and base_query is None:
            query = query.where(select(ProjectTechnology.project_id).join(Technology).where(ProjectTechnology.project_id == Project.id, Technology.slug.in_(technology_slugs)).exists())
        if status and base_query is None:
            if status not in STATUSES:
                raise HTTPException(422, "invalid_input")
            query = query.where(Project.development_status == status)
        count = db.scalar(select(func.count()).select_from(query.with_only_columns(Project.id).order_by().subquery())) or 0
        page, size = page_values(request)
        sort = request.query_params.get("sort", "newest")
        if sort not in {"relevance", "newest", "updated", "popular", "name"} or (sort == "relevance" and not term):
            sort = "newest"
        likes = project_like_counts()
        if sort == "popular":
            query = query.outerjoin(likes, likes.c.project_id == Project.id)
            order = (func.coalesce(likes.c["count"], 0).desc(), Project.id.desc())
        elif sort == "name":
            order = (Project.name.asc(), Project.id.asc())
        elif sort == "updated":
            order = (Project.updated_at.desc(), Project.id.desc())
        elif sort == "relevance":
            rank = case((Project.name == term, 0), (Project.name.like(term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%", escape="\\"), 1), (Project.name.like(like_pattern(term), escape="\\"), 2), else_=3)
            order = (rank, Project.id.desc())
        else:
            order = (Project.published_at.desc(), Project.id.desc())
        items = db.scalars(eager_projects(query).order_by(*order).limit(size).offset((page - 1) * size)).all()
        ids = [item.id for item in items]
        like_counts = likes_map(db, ids)
        return render_page(request, db, "project_list.html", {"projects": items, "project_technologies": technology_map(db, ids), "like_counts": like_counts, "categories": db.scalars(select(Category).where(Category.active.is_(True)).order_by(Category.sort_order, Category.id)).all(), "technologies": db.scalars(select(Technology).where(Technology.active.is_(True)).order_by(Technology.sort_order, Technology.id)).all(), "selected_technologies": technology_slugs, "statuses": sorted(STATUSES), "page": page, "page_size": size, "total": count, "heading": heading, "sort": sort, "term": term, "page_title": heading or CATALOG[locale_for(request, settings, current_user(request, db, settings)[0])]["project_directory"]})

    @router.get("/developers")
    def developers(request: Request):
        with factory() as db:
            query = select(DeveloperProfile).join(User, User.id == DeveloperProfile.user_id).where(DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False), User.status == "active")
            name = search_term(request)
            technologies = [value for value in request.query_params.getlist("technology") if value]
            if len(technologies) > 50 or any(len(value) > 100 for value in technologies):
                raise HTTPException(422, "invalid_input")
            query = query.join(UserProfile, UserProfile.user_id == User.id)
            query = developer_search(query, name)
            if technologies:
                query = query.where(select(DeveloperTechnology.user_id).join(Technology).where(DeveloperTechnology.user_id == DeveloperProfile.user_id, Technology.slug.in_(technologies)).exists())
            total = db.scalar(select(func.count()).select_from(query.with_only_columns(DeveloperProfile.user_id).order_by().subquery())) or 0
            page, size = page_values(request)
            sort = request.query_params.get("sort", "newest")
            if sort not in {"relevance", "newest", "updated", "followed", "name"} or (sort == "relevance" and not name):
                sort = "newest"
            if sort == "followed":
                follows = follower_counts()
                query = query.outerjoin(follows, follows.c.user_id == DeveloperProfile.user_id)
                order = (func.coalesce(follows.c["count"], 0).desc(), DeveloperProfile.user_id.desc())
            elif sort == "name":
                order = (UserProfile.display_name.asc(), DeveloperProfile.user_id.asc())
            elif sort == "updated":
                order = (DeveloperProfile.updated_at.desc(), DeveloperProfile.user_id.desc())
            elif sort == "relevance":
                prefix = name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
                rank = case((User.username == name, 0), (UserProfile.display_name == name, 0), (User.username.like(prefix, escape="\\"), 1), (UserProfile.display_name.like(prefix, escape="\\"), 1), (User.username.like(like_pattern(name), escape="\\"), 2), (UserProfile.display_name.like(like_pattern(name), escape="\\"), 2), else_=3)
                order = (rank, DeveloperProfile.user_id.desc())
            else:
                order = (DeveloperProfile.created_at.desc(), DeveloperProfile.user_id.desc())
            profiles = db.scalars(query.options(selectinload(DeveloperProfile.user).selectinload(User.profile), selectinload(DeveloperProfile.avatar_media)).order_by(*order).limit(size).offset((page - 1) * size)).all()
            ids = [profile.user_id for profile in profiles]
            counts = dict(db.execute(select(personal_owner_column(), func.count(Project.id)).where(personal_owner_column().in_(ids), public_filter(), ~select(OrganizationProject.project_id).where(OrganizationProject.project_id==Project.id,OrganizationProject.owned.is_(True)).correlate(Project).exists()).group_by(personal_owner_column())).all()) if ids else {}
            tech_map = {user_id: [] for user_id in ids}
            if ids:
                for user_id, tech in db.execute(select(DeveloperTechnology.user_id, Technology).join(Technology).where(DeveloperTechnology.user_id.in_(ids)).order_by(Technology.sort_order, Technology.id)).all():
                    tech_map[user_id].append(tech)
            follow_counts = dict(db.execute(select(DeveloperFollow.following_id, func.count(DeveloperFollow.id)).join(User, User.id == DeveloperFollow.follower_id).join(DeveloperProfile, DeveloperProfile.user_id == User.id).where(DeveloperFollow.following_id.in_(ids), User.status == "active", DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False)).group_by(DeveloperFollow.following_id)).all()) if ids else {}
            return render_page(request, db, "developer_list.html", {"profiles": profiles, "counts": counts, "follow_counts": follow_counts, "developer_technologies": tech_map, "technologies": db.scalars(select(Technology).where(Technology.active.is_(True)).order_by(Technology.sort_order, Technology.id)).all(), "selected_technologies": technologies, "sort": sort, "term": name, "page": page, "page_size": size, "total": total, "page_title": CATALOG[locale_for(request, settings, current_user(request, db, settings)[0])]["developer_directory"]})

    @router.get("/developers/{username}")
    def developer_detail(request: Request, username: str):
        with factory() as db:
            profile = db.scalar(select(DeveloperProfile).join(User, User.id == DeveloperProfile.user_id).options(selectinload(DeveloperProfile.user).selectinload(User.profile), selectinload(DeveloperProfile.avatar_media)).where(User.username == username, User.status == "active", DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False)))
            if profile is None:
                raise HTTPException(404, "not_found")
            projects = project_query().where(personal_project_filter(profile.user_id), public_filter())
            count = db.scalar(select(func.count(Project.id)).where(personal_project_filter(profile.user_id), public_filter())) or 0
            page, size = page_values(request)
            items = db.scalars(projects.order_by(Project.published_at.desc(), Project.id.desc()).limit(size).offset((page - 1) * size)).all()
            links = [link for link in db.scalars(select(DeveloperLink).where(DeveloperLink.user_id == profile.user_id).order_by(DeveloperLink.sort_order, DeveloperLink.id)).all() if safe_url(link.url)]
            techs = db.scalars(select(Technology).join(DeveloperTechnology).where(DeveloperTechnology.user_id == profile.user_id).order_by(Technology.name)).all()
            viewer, _ = current_user(request, db, settings)
            public_follower = select(User.id).join(DeveloperProfile, DeveloperProfile.user_id == User.id).where(User.status == "active", DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False))
            followers = db.scalar(select(func.count(DeveloperFollow.id)).where(DeveloperFollow.following_id == profile.user_id, DeveloperFollow.follower_id.in_(public_follower))) or 0
            following = db.scalar(select(func.count(DeveloperFollow.id)).where(DeveloperFollow.follower_id == profile.user_id, DeveloperFollow.following_id.in_(public_follower))) or 0
            is_following = bool(viewer and db.scalar(select(DeveloperFollow.id).where(DeveloperFollow.follower_id == viewer.id, DeveloperFollow.following_id == profile.user_id)))
            can_message = bool(viewer and settings.communication_enabled and settings.direct_messages_enabled and message_allowed(db, viewer.id, profile.user_id))
            return render_page(request, db, "developer_detail.html", {"developer": profile, "links": links, "public_website": safe_url(profile.user.profile.website_url), "developer_techs": techs, "projects": items, "project_technologies": technology_map(db, [item.id for item in items]), "like_counts": likes_map(db, [item.id for item in items]), "followers": followers, "following": following, "is_following": is_following, "can_message": can_message, "page": page, "page_size": size, "total": count, "page_title": profile.user.profile.display_name, "meta_description": profile.headline, "og_image_url": settings.base_url.rstrip("/") + f"/media/{profile.avatar_media_id}" if profile.avatar_media_id else None})

    @router.get("/projects")
    def projects(request: Request):
        with factory() as db:
            return public_projects(request, db)

    @router.get("/projects/{username}/{slug}")
    def project_detail(request: Request, username: str, slug: str):
        with factory() as db:
            project = db.scalar(project_query().join(User, User.id == Project.owner_id).where(User.username == username, Project.slug == slug))
            viewer, _ = current_user(request, db, settings)
            if not can_view_project(db, settings, project, getattr(viewer, "id", None)) or project.visibility != "public" and not settings.collaboration_enabled:
                raise HTTPException(404, "not_found")
            images = db.scalars(select(ProjectImage).options(selectinload(ProjectImage.media)).where(ProjectImage.project_id == project.id).order_by(ProjectImage.sort_order, ProjectImage.id)).all()
            techs = db.scalars(select(Technology).join(ProjectTechnology).where(ProjectTechnology.project_id == project.id).order_by(Technology.name)).all()
            owner_profile_public = db.scalar(select(DeveloperProfile.user_id).where(DeveloperProfile.user_id == project.owner_id, DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False))) is not None
            viewer, _ = current_user(request, db, settings)
            likes = db.scalar(select(func.count(ProjectLike.id)).join(User, User.id == ProjectLike.user_id).where(ProjectLike.project_id == project.id, User.status == "active")) or 0
            liked = bool(viewer and db.scalar(select(ProjectLike.id).where(ProjectLike.user_id == viewer.id, ProjectLike.project_id == project.id)))
            bookmarked = bool(viewer and db.scalar(select(ProjectBookmark.id).where(ProjectBookmark.user_id == viewer.id, ProjectBookmark.project_id == project.id)))
            stable, prerelease = latest_releases(db.scalars(select(Release).where(Release.project_id == project.id, Release.status == "published", Release.visibility == "public", Release.restricted.is_(False)).order_by(Release.published_at.desc(), Release.id.desc()).execution_options(yield_per=200)))
            recent_comments = db.scalars(select(ProjectComment).where(ProjectComment.project_id == project.id, ProjectComment.root_id.is_(None)).order_by(ProjectComment.id.desc()).limit(3)).all() if settings.communication_enabled and settings.project_comments_enabled else []
            return render_page(request, db, "project_detail.html", {"project": project, "images": images, "project_techs": techs, "owner_profile_public": owner_profile_public, "likes": likes, "liked": liked, "bookmarked": bookmarked, "latest_stable": stable, "latest_prerelease": prerelease, "recent_comments": recent_comments, "page_title": project.name, "meta_description": project.summary, "og_image_url": settings.base_url.rstrip("/") + f"/media/{project.cover_media_id}" if project.cover_media_id else None})

    @router.get("/categories/{slug}")
    def category_detail(request: Request, slug: str):
        with factory() as db:
            category = db.scalar(select(Category).where(Category.slug == slug))
            if category is None:
                raise HTTPException(404, "not_found")
            query = project_query(False).join(User, Project.owner_id == User.id).where(public_filter(), Project.category_id == category.id)
            viewer, _ = current_user(request, db, settings)
            words = CATALOG[locale_for(request, settings, viewer)]
            return public_projects(request, db, query, category_label(category, words))

    @router.get("/technologies/{slug}")
    def technology_detail(request: Request, slug: str):
        with factory() as db:
            technology = db.scalar(select(Technology).where(Technology.slug == slug))
            if technology is None:
                raise HTTPException(404, "not_found")
            query = project_query(False).join(User, Project.owner_id == User.id).join(ProjectTechnology, ProjectTechnology.project_id == Project.id).where(public_filter(), ProjectTechnology.technology_id == technology.id)
            return public_projects(request, db, query, technology.name)

    def profile_context(db, user_id: int, form_values=None):
        profile = db.get(DeveloperProfile, user_id)
        links = db.scalars(select(DeveloperLink).where(DeveloperLink.user_id == user_id).order_by(DeveloperLink.sort_order, DeveloperLink.id)).all() if profile else []
        selected = set(db.scalars(select(DeveloperTechnology.technology_id).where(DeveloperTechnology.user_id == user_id)).all()) if profile else set()
        if form_values is not None:
            links = [SimpleNamespace(kind=kind, url=url, sort_order=order) for order, (kind, url) in enumerate(zip(form_values.getlist("link_kind"), form_values.getlist("link_url")))][:10]
            selected = {int(value) for value in form_values.getlist("technology_id") if str(value).isdigit()}
        return {"developer": profile, "links": links, "selected_technologies": selected, "technologies": db.scalars(select(Technology).where(or_(Technology.active.is_(True), Technology.id.in_(selected))).order_by(Technology.kind, Technology.name)).all(), "link_types": sorted(LINK_TYPES), "form_values": form_values or {}}

    @router.get("/dashboard/profile")
    def profile_manage(request: Request):
        with factory() as db:
            user = require_member(request, db, settings)
            return render_page(request, db, "developer_form.html", profile_context(db, user.id))

    @router.post("/dashboard/profile")
    async def profile_save(request: Request):
        form = await request.form()
        require_csrf(request, form)
        def save():
            with factory.begin() as db:
                user = require_member(request, db, settings)
                headline = text_field(form, "headline", 160)
                bio = text_field(form, "biography", 5000)
                location = text_field(form, "location", 120)
                company = text_field(form, "company", 120)
                website = valid_url(form.get("website_url"))
                visibility = str(form.get("visibility", "private"))
                if visibility not in {"private", "public"}:
                    raise HTTPException(422, "invalid_input")
                kinds = form.getlist("link_kind")
                urls = form.getlist("link_url")
                if len(kinds) != len(urls) or len(kinds) > 10:
                    raise HTTPException(422, "invalid_input")
                links = []
                for order, (kind, url) in enumerate(zip(kinds, urls)):
                    parsed_url = valid_url(url)
                    if kind not in LINK_TYPES or (parsed_url is None and str(url).strip()):
                        raise HTTPException(422, "invalid_input")
                    if parsed_url:
                        links.append((kind, parsed_url, order))
                ids = {int(value) for value in form.getlist("technology_id") if str(value).isdigit()}
                if len(ids) > 30 or len(ids) != len(form.getlist("technology_id")):
                    raise HTTPException(422, "invalid_input")
                existing_ids = set(db.scalars(select(DeveloperTechnology.technology_id).where(DeveloperTechnology.user_id == user.id)).all())
                valid_ids = set(db.scalars(select(Technology.id).where(Technology.id.in_(ids), or_(Technology.active.is_(True), Technology.id.in_(existing_ids)))).all()) if ids else set()
                if ids != valid_ids:
                    raise HTTPException(422, "invalid_technology")
                profile = db.get(DeveloperProfile, user.id)
                if profile is None:
                    profile = DeveloperProfile(user_id=user.id)
                    db.add(profile)
                if user.profile is None:
                    user.profile = UserProfile(user_id=user.id, display_name=user.username)
                profile.headline = headline
                profile.location = location
                profile.company = company
                profile.visibility = visibility
                profile.updated_at = utcnow()
                user.profile.bio = bio
                user.profile.website_url = website
                db.execute(delete(DeveloperLink).where(DeveloperLink.user_id == user.id))
                db.execute(delete(DeveloperTechnology).where(DeveloperTechnology.user_id == user.id))
                for kind, url, order in links:
                    db.add(DeveloperLink(user_id=user.id, kind=kind, url=url, sort_order=order))
                for technology_id in ids:
                    db.add(DeveloperTechnology(user_id=user.id, technology_id=technology_id))
                db.add(AuditLog(actor_id=user.id, action="developer.profile.updated", target_type="developer_profile", target_id=user.id))
        try:
            await run_in_threadpool(save)
        except HTTPException as exc:
            with factory() as db:
                user = require_member(request, db, settings)
                values = {key: str(form.get(key, "")) for key in ("headline", "biography", "location", "company", "website_url", "visibility")}
                return render_page(request, db, "developer_form.html", {**profile_context(db, user.id, form), "form_values": values, "error": str(exc.detail)}, exc.status_code)
        return RedirectResponse("/dashboard/profile?notice=developer_saved", 303)

    @router.get("/dashboard/profile/preview")
    def profile_preview(request: Request):
        with factory() as db:
            user = require_member(request, db, settings)
            profile = db.get(DeveloperProfile, user.id)
            if profile is None:
                raise HTTPException(404, "not_found")
            links = [link for link in db.scalars(select(DeveloperLink).where(DeveloperLink.user_id == user.id).order_by(DeveloperLink.sort_order)).all() if safe_url(link.url)]
            techs = db.scalars(select(Technology).join(DeveloperTechnology).where(DeveloperTechnology.user_id == user.id).order_by(Technology.name)).all()
            projects = db.scalars(project_query().where(personal_project_filter(user.id), public_filter()).order_by(Project.id.desc()).limit(settings.directory_page_size)).all()
            return render_page(request, db, "developer_detail.html", {"developer": profile, "links": links, "public_website": safe_url(user.profile.website_url), "developer_techs": techs, "projects": projects, "project_technologies": technology_map(db, [item.id for item in projects]), "page": 1, "total": len(projects), "preview": True})

    def project_context(db, project=None, form_values=None, error=None, user_id=None):
        selected = set(db.scalars(select(ProjectTechnology.technology_id).where(ProjectTechnology.project_id == project.id)).all()) if project else set()
        if form_values is not None:
            selected = {int(value) for value in form_values.getlist("technology_id") if str(value).isdigit()}
        organizations = db.scalars(select(Organization).where(or_(Organization.owner_id == user_id, select(OrganizationMember.user_id).where(OrganizationMember.organization_id == Organization.id, OrganizationMember.user_id == user_id, OrganizationMember.role == "admin").exists())).order_by(Organization.name,Organization.id).limit(100)).all() if not project and user_id and settings.collaboration_enabled else []
        return {"project": project, "organizations": organizations, "form_values": form_values or {}, "error": error, "categories": db.scalars(select(Category).where(or_(Category.active.is_(True), Category.id == (project.category_id if project else None))).order_by(Category.sort_order, Category.id)).all(), "technologies": db.scalars(select(Technology).where(or_(Technology.active.is_(True), Technology.id.in_(selected))).order_by(Technology.kind, Technology.name)).all(), "selected_technologies": selected, "statuses": sorted(STATUSES)}

    def project_values(db, form, project=None):
        name = text_field(form, "name", 120, True)
        slug = text_field(form, "slug", 100, True)
        if SLUG.fullmatch(slug) is None or len(slug) < 3 or (project and project.published_at and slug != project.slug):
            raise HTTPException(422, "invalid_slug")
        summary = text_field(form, "summary", 300, True)
        description = text_field(form, "description", 10000)
        license_name = text_field(form, "license_name", 100)
        status = str(form.get("development_status", "development"))
        if status not in STATUSES:
            raise HTTPException(422, "invalid_input")
        category_value = str(form.get("category_id", ""))
        category_id = int(category_value) if category_value.isdigit() else None
        if category_value and category_id is None:
            raise HTTPException(422, "invalid_category")
        if category_id and db.scalar(select(Category.id).where(Category.id == category_id, or_(Category.active.is_(True), Category.id == (project.category_id if project else None)))) is None:
            raise HTTPException(422, "invalid_category")
        raw_ids = form.getlist("technology_id")
        if len(raw_ids) > 30 or any(not str(value).isdigit() for value in raw_ids):
            raise HTTPException(422, "invalid_technology")
        ids = {int(value) for value in raw_ids}
        existing_ids = set(db.scalars(select(ProjectTechnology.technology_id).where(ProjectTechnology.project_id == project.id)).all()) if project else set()
        if len(ids) != len(raw_ids) or (ids and ids != set(db.scalars(select(Technology.id).where(Technology.id.in_(ids), or_(Technology.active.is_(True), Technology.id.in_(existing_ids)))).all())):
            raise HTTPException(422, "invalid_technology")
        return {"name": name, "slug": slug, "summary": summary, "description": description, "category_id": category_id, "license_name": license_name, "development_status": status, "repository_url": valid_url(form.get("repository_url")), "website_url": valid_url(form.get("website_url")), "demo_url": valid_url(form.get("demo_url")), "documentation_url": valid_url(form.get("documentation_url"))}, ids

    @router.get("/dashboard/projects")
    def own_projects(request: Request):
        with factory() as db:
            user = require_member(request, db, settings)
            page = page_number(request)
            total = db.scalar(select(func.count(Project.id)).where(manager_filter(user.id, settings.collaboration_enabled))) or 0
            projects = db.scalars(project_query().where(manager_filter(user.id, settings.collaboration_enabled)).order_by(Project.updated_at.desc(), Project.id.desc()).limit(settings.directory_page_size).offset((page - 1) * settings.directory_page_size)).all()
            return render_page(request, db, "own_projects.html", {"projects": projects, "page": page, "total": total})

    @router.get("/dashboard/projects/create")
    def project_create_page(request: Request):
        with factory() as db:
            user = require_member(request, db, settings)
            return render_page(request, db, "project_form.html", project_context(db,user_id=user.id))

    @router.post("/dashboard/projects/create")
    async def project_create(request: Request):
        form = await request.form()
        require_csrf(request, form)
        def save():
            with factory.begin() as db:
                user = require_member(request, db, settings)
                values, ids = project_values(db, form)
                organization_id = str(form.get("organization_id", ""))
                organization = None
                if organization_id:
                    if not settings.collaboration_enabled or not organization_id.isdigit() or len(organization_id)>18:
                        raise HTTPException(422,"invalid_input")
                    organization = db.get(Organization,int(organization_id),with_for_update=True)
                    if organization_role(db,organization,user.id,True) not in {"owner","admin"}:
                        raise HTTPException(404,"not_found")
                project = Project(owner_id=user.id, **values, visibility="private")
                db.add(project)
                db.flush()
                if organization:
                    db.add(OrganizationProject(project_id=project.id,organization_id=organization.id,owned=True))
                    db.add(AuditLog(actor_id=user.id,action="organization.project_created",target_type="organization",target_id=organization.id))
                for technology_id in ids:
                    db.add(ProjectTechnology(project_id=project.id, technology_id=technology_id))
                db.add(AuditLog(actor_id=user.id, action="project.created", target_type="project", target_id=project.id))
                return project.id
        try:
            project_id = await run_in_threadpool(save)
        except (HTTPException, IntegrityError) as exc:
            with factory() as db:
                user = require_member(request, db, settings)
                error = str(exc.detail) if isinstance(exc, HTTPException) else "duplicate_slug"
                status = exc.status_code if isinstance(exc, HTTPException) else 409
                return render_page(request, db, "project_form.html", project_context(db, form_values=form, error=error,user_id=user.id), status)
        return RedirectResponse(f"/dashboard/projects/{project_id}?notice=project_saved", 303)

    @router.get("/dashboard/projects/{project_id}")
    def own_project_detail(request: Request, project_id: int):
        with factory() as db:
            user = require_member(request, db, settings)
            project = owned_project(db, project_id, user.id, settings)
            images = db.scalars(select(ProjectImage).options(selectinload(ProjectImage.media)).where(ProjectImage.project_id == project.id).order_by(ProjectImage.sort_order, ProjectImage.id)).all()
            techs = db.scalars(select(Technology).join(ProjectTechnology).where(ProjectTechnology.project_id == project.id).order_by(Technology.name)).all()
            stable, prerelease = latest_releases(db.scalars(select(Release).where(Release.project_id == project.id, Release.status == "published").order_by(Release.published_at.desc(), Release.id.desc()).execution_options(yield_per=200)))
            return render_page(request, db, "project_detail.html", {"project": project, "images": images, "project_techs": techs, "latest_stable": stable, "latest_prerelease": prerelease, "preview": True})

    def editable_project(db, project_id, user_id):
        project = db.scalar(project_query().where(Project.id == project_id).with_for_update())
        if not delegated(db, settings, project, user_id, "editor", True):
            raise HTTPException(404, "not_found")
        return project

    @router.get("/dashboard/projects/{project_id}/edit")
    def project_edit_page(request: Request, project_id: int):
        with factory() as db:
            user = require_member(request, db, settings)
            project = editable_project(db, project_id, user.id)
            return render_page(request, db, "project_form.html", project_context(db, project))

    @router.post("/dashboard/projects/{project_id}/edit")
    async def project_edit(request: Request, project_id: int):
        form = await request.form()
        require_csrf(request, form)
        delegated_edit = False
        def save():
            nonlocal delegated_edit
            with factory.begin() as db:
                user = require_member(request, db, settings)
                project = editable_project(db, project_id, user.id)
                delegated_edit = not can_manage(db, settings, project, user.id, True)
                values, ids = project_values(db, form, project)
                if (delegated_edit and (values["slug"] != project.slug or values["development_status"] != project.development_status)) or ((ownership(db,project) or project.personal_owner_id) and values["slug"] != project.slug):
                    raise HTTPException(403, "forbidden")
                old_ids = set(db.scalars(select(ProjectTechnology.technology_id).where(ProjectTechnology.project_id == project.id)).all())
                changed = any(getattr(project, key) != value for key, value in values.items()) or old_ids != set(ids)
                if not changed:
                    return
                for key, value in values.items():
                    setattr(project, key, value)
                project.updated_at = utcnow()
                db.execute(delete(ProjectTechnology).where(ProjectTechnology.project_id == project.id))
                for technology_id in ids:
                    db.add(ProjectTechnology(project_id=project.id, technology_id=technology_id))
                db.add(AuditLog(actor_id=user.id, action="project.updated", target_type="project", target_id=project.id))
                record_organization_activity(db, project, user.id, "project_updated")
                if project.visibility == "public":
                    record_activity(db, user.id, project.id, "project.updated")
        try:
            await run_in_threadpool(save)
        except (HTTPException, IntegrityError) as exc:
            with factory() as db:
                user = require_member(request, db, settings)
                project = editable_project(db, project_id, user.id)
                error = str(exc.detail) if isinstance(exc, HTTPException) else "duplicate_slug"
                status = exc.status_code if isinstance(exc, HTTPException) else 409
                return render_page(request, db, "project_form.html", project_context(db, project, form, error), status)
        return RedirectResponse(f"/collaboration/projects/{project_id}" if delegated_edit else f"/dashboard/projects/{project_id}?notice=project_saved", 303)

    @router.post("/dashboard/projects/{project_id}/visibility")
    async def project_visibility(request: Request, project_id: int):
        form = await request.form()
        require_csrf(request, form)
        visibility = str(form.get("visibility", ""))
        if visibility not in {"private", "public"}:
            raise HTTPException(422, "invalid_input")
        def save():
            with factory.begin() as db:
                user = require_member(request, db, settings)
                project = owned_project(db, project_id, user.id, settings, True)
                if project.visibility == visibility:
                    return
                was_private = project.visibility == "private"
                project.visibility = visibility
                if visibility == "public" and project.published_at is None:
                    project.published_at = utcnow()
                project.updated_at = utcnow()
                db.add(AuditLog(actor_id=user.id, action="project.visibility.updated", target_type="project", target_id=project.id))
                record_organization_activity(db, project, user.id, "project_visibility_updated")
                if was_private and visibility == "public":
                    record_activity(db, user.id, project.id, "project.published")
        await run_in_threadpool(save)
        return RedirectResponse(f"/dashboard/projects/{project_id}?notice=visibility_changed", 303)

    @router.post("/dashboard/projects/{project_id}/delete")
    async def project_delete(request: Request, project_id: int):
        form = await request.form()
        require_csrf(request, form)
        def remove():
            with factory.begin() as db:
                user = require_member(request, db, settings)
                db.scalar(select(User.id).where(User.id == user.id).with_for_update())
                project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
                if not is_owner(db, settings, project, user.id, True):
                    raise HTTPException(404, "not_found")
                if str(form.get("confirm_name", "")) != project.name:
                    raise HTTPException(422, "delete_confirmation_invalid")
                images = db.scalars(select(ProjectImage).where(ProjectImage.project_id == project.id)).all()
                media_ids = [image.media_id for image in images]
                if project.cover_media_id:
                    media_ids.append(project.cover_media_id)
                db.execute(delete(ProjectImage).where(ProjectImage.project_id == project.id))
                db.execute(delete(ProjectTechnology).where(ProjectTechnology.project_id == project.id))
                db.execute(delete(ProjectLike).where(ProjectLike.project_id == project.id))
                db.execute(delete(ProjectBookmark).where(ProjectBookmark.project_id == project.id))
                release_keys = remove_project_releases(db, project.id)
                db.execute(delete(SocialActivity).where(SocialActivity.project_id == project.id))
                db.delete(project)
                for media_id in media_ids:
                    retire_media(db, db.get(MediaAsset, media_id))
                db.add(AuditLog(actor_id=user.id, action="project.deleted", target_type="project", target_id=project_id))
                return media_ids, release_keys
        media_ids, release_keys = await run_in_threadpool(remove)
        for media_id in media_ids:
            await run_in_threadpool(clean_retired_media, factory, settings, media_id)
        await run_in_threadpool(cleanup_keys, factory, settings, release_keys)
        return RedirectResponse("/dashboard/projects?notice=project_deleted", 303)

    async def prepared_upload(request, form, kind, project_id=None):
        upload = form.get("image")
        if not isinstance(upload, UploadFile):
            raise HTTPException(422, "media_invalid")
        limit = settings.media_avatar_max_bytes if kind == "avatar" else settings.media_cover_max_bytes if kind == "cover" else settings.media_gallery_max_bytes
        dimension = 512 if kind == "avatar" else 1600 if kind == "cover" else 1920
        def authorize():
            with factory.begin() as db:
                user = require_member(request, db, settings)
                if project_id is not None and not can_manage(db, settings, db.get(Project, project_id), user.id):
                    raise HTTPException(404, "not_found")
                limit_request(db, f"media-upload:{user.id}", 60, 3600)
        await run_in_threadpool(authorize)
        limiter = request.app.state.media_encode_limiter
        try:
            with anyio.fail_after(2):
                await limiter.acquire()
        except TimeoutError:
            raise HTTPException(503, "request_failed", headers={"Retry-After": "5"}) from None
        try:
            data = await read_image_upload(upload, limit)
            encoded, input_mime, width, height = await run_in_threadpool(encode_image, data, upload.content_type, settings.media_max_pixels, dimension, settings.media_webp_quality)
        finally:
            limiter.release()
        original_name = (upload.filename or "image")[:255]
        return encoded, input_mime, width, height, original_name

    def store_image(request, image_data, kind, project_id=None, alt_text=""):
        encoded, input_mime, width, height, original_name = image_data
        key = None
        old_id = None
        try:
            with factory.begin() as db:
                user = require_member(request, db, settings)
                db.scalar(select(User.id).where(User.id == user.id).with_for_update())
                project = None
                profile = None
                if kind == "avatar":
                    profile = db.get(DeveloperProfile, user.id)
                    if profile is None:
                        profile = DeveloperProfile(user_id=user.id)
                        db.add(profile)
                        db.flush()
                    old_id = profile.avatar_media_id
                else:
                    project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
                    if not can_manage(db, settings, project, user.id, True):
                        raise HTTPException(404, "not_found")
                    if kind == "cover":
                        old_id = project.cover_media_id
                    else:
                        count = db.scalar(select(func.count(ProjectImage.id)).where(ProjectImage.project_id == project.id)) or 0
                        if count >= settings.media_gallery_max_count:
                            raise HTTPException(422, "gallery_limit")
                replaced = db.get(MediaAsset, old_id) if old_id else None
                usage = used_bytes(db, user.id)
                if usage + len(encoded) > settings.media_user_max_bytes:
                    raise HTTPException(413, "media_quota")
                key = write_media(settings, encoded)
                asset = MediaAsset(owner_id=user.id, storage_key=key, original_name=original_name, input_mime=input_mime, encoded_mime="image/webp", file_size=len(encoded), width=width, height=height, state="active")
                db.add(asset)
                db.flush()
                if kind == "avatar":
                    profile.avatar_media_id = asset.id
                    profile.updated_at = utcnow()
                elif kind == "cover":
                    project.cover_media_id = asset.id
                    project.updated_at = utcnow()
                else:
                    order = db.scalar(select(func.coalesce(func.max(ProjectImage.sort_order), 0)).where(ProjectImage.project_id == project.id)) or 0
                    db.add(ProjectImage(project_id=project.id, media_id=asset.id, alt_text=alt_text, sort_order=order + 1))
                retire_media(db, replaced)
                db.add(AuditLog(actor_id=user.id, action=f"media.{kind}.uploaded", target_type="media_asset", target_id=asset.id))
                if project and project.visibility == "public":
                    record_activity(db, user.id, project.id, "project.updated")
        except Exception:
            if key:
                try:
                    media_path(settings, key).unlink(missing_ok=True)
                except OSError:
                    pass
            raise
        if old_id:
            clean_retired_media(factory, settings, old_id)

    @router.post("/dashboard/profile/avatar")
    async def avatar_upload(request: Request):
        async with request.form(max_files=1, max_fields=10, max_part_size=4096) as form:
            require_csrf(request, form)
            image_data = await prepared_upload(request, form, "avatar")
            await run_in_threadpool(store_image, request, image_data, "avatar")
        return RedirectResponse("/settings/profile?notice=media_saved", 303)

    @router.post("/dashboard/projects/{project_id}/cover")
    async def cover_upload(request: Request, project_id: int):
        async with request.form(max_files=1, max_fields=10, max_part_size=4096) as form:
            require_csrf(request, form)
            image_data = await prepared_upload(request, form, "cover", project_id)
            await run_in_threadpool(store_image, request, image_data, "cover", project_id)
        return RedirectResponse(f"/dashboard/projects/{project_id}/images?notice=media_saved", 303)

    @router.post("/dashboard/projects/{project_id}/images")
    async def gallery_upload(request: Request, project_id: int):
        async with request.form(max_files=1, max_fields=10, max_part_size=4096) as form:
            require_csrf(request, form)
            alt_text = text_field(form, "alt_text", 200)
            image_data = await prepared_upload(request, form, "gallery", project_id)
            await run_in_threadpool(store_image, request, image_data, "gallery", project_id, alt_text)
        return RedirectResponse(f"/dashboard/projects/{project_id}/images?notice=media_saved", 303)

    def remove_image(request, kind, project_id=None, image_id=None):
        with factory.begin() as db:
            user = require_member(request, db, settings)
            db.scalar(select(User.id).where(User.id == user.id).with_for_update())
            if kind == "avatar":
                profile = db.scalar(select(DeveloperProfile).where(DeveloperProfile.user_id == user.id).with_for_update())
                if profile is None or profile.avatar_media_id is None:
                    raise HTTPException(404, "not_found")
                media_id = profile.avatar_media_id
                profile.avatar_media_id = None
                profile.updated_at = utcnow()
            else:
                project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
                if not can_manage(db, settings, project, user.id, True):
                    raise HTTPException(404, "not_found")
                if kind == "cover":
                    if project.cover_media_id is None:
                        raise HTTPException(404, "not_found")
                    media_id = project.cover_media_id
                    project.cover_media_id = None
                else:
                    image = db.scalar(select(ProjectImage).where(ProjectImage.id == image_id, ProjectImage.project_id == project.id))
                    if image is None:
                        raise HTTPException(404, "not_found")
                    media_id = image.media_id
                    db.delete(image)
                project.updated_at = utcnow()
                if project.visibility == "public":
                    record_activity(db, user.id, project.id, "project.updated")
            retire_media(db, db.get(MediaAsset, media_id))
            db.add(AuditLog(actor_id=user.id, action=f"media.{kind}.removed", target_type="media_asset", target_id=media_id))
        clean_retired_media(factory, settings, media_id)

    @router.post("/dashboard/profile/avatar/remove")
    async def avatar_remove(request: Request):
        form = await request.form()
        require_csrf(request, form)
        await run_in_threadpool(remove_image, request, "avatar")
        return RedirectResponse("/settings/profile", 303)

    @router.get("/dashboard/projects/{project_id}/images")
    def project_images_page(request: Request, project_id: int):
        with factory() as db:
            user = require_member(request, db, settings)
            project = owned_project(db, project_id, user.id, settings)
            images = db.scalars(select(ProjectImage).options(selectinload(ProjectImage.media)).where(ProjectImage.project_id == project.id).order_by(ProjectImage.sort_order, ProjectImage.id)).all()
            return render_page(request, db, "project_images.html", {"project": project, "images": images})

    @router.post("/dashboard/projects/{project_id}/cover/remove")
    async def cover_remove(request: Request, project_id: int):
        form = await request.form()
        require_csrf(request, form)
        await run_in_threadpool(remove_image, request, "cover", project_id)
        return RedirectResponse(f"/dashboard/projects/{project_id}/images", 303)

    @router.post("/dashboard/projects/{project_id}/images/{image_id}/remove")
    async def gallery_remove(request: Request, project_id: int, image_id: int):
        form = await request.form()
        require_csrf(request, form)
        await run_in_threadpool(remove_image, request, "gallery", project_id, image_id)
        return RedirectResponse(f"/dashboard/projects/{project_id}/images", 303)

    @router.post("/dashboard/projects/{project_id}/images/{image_id}/edit")
    async def gallery_edit(request: Request, project_id: int, image_id: int):
        form = await request.form()
        require_csrf(request, form)
        alt_text = text_field(form, "alt_text", 200)
        direction = str(form.get("direction", "keep"))
        if direction not in {"up", "down", "keep"}:
            raise HTTPException(422, "invalid_input")
        def save():
            with factory.begin() as db:
                user = require_member(request, db, settings)
                project = db.scalar(select(Project).where(Project.id == project_id).with_for_update())
                if not can_manage(db, settings, project, user.id, True):
                    raise HTTPException(404, "not_found")
                images = db.scalars(select(ProjectImage).where(ProjectImage.project_id == project_id).order_by(ProjectImage.sort_order, ProjectImage.id)).all()
                index = next((position for position, item in enumerate(images) if item.id == image_id), None)
                if index is None:
                    raise HTTPException(404, "not_found")
                neighbor = index - 1 if direction == "up" else index + 1
                moved = direction != "keep" and 0 <= neighbor < len(images)
                if images[index].alt_text == alt_text and not moved:
                    return
                images[index].alt_text = alt_text
                if moved:
                    images[index], images[neighbor] = images[neighbor], images[index]
                    for order, item in enumerate(images):
                        item.sort_order = order
                project.updated_at = utcnow()
                if project.visibility == "public":
                    record_activity(db, user.id, project.id, "project.updated")
        await run_in_threadpool(save)
        return RedirectResponse(f"/dashboard/projects/{project_id}/images", 303)

    @router.get("/media/{media_id}")
    def media_delivery(request: Request, media_id: int):
        with factory() as db:
            asset = db.get(MediaAsset, media_id)
            if asset is None or asset.state != "active":
                raise HTTPException(404, "not_found")
            user, _ = current_user(request, db, settings)
            admin = bool(user and has_permission(db, user.id, "admin.access") and has_permission(db, user.id, "content.read"))
            project = db.scalar(project_query(eager=False).where(or_(Project.cover_media_id == media_id, select(ProjectImage.id).where(ProjectImage.project_id == Project.id, ProjectImage.media_id == media_id).exists())))
            public_avatar = db.scalar(select(DeveloperProfile.user_id).join(User, User.id == DeveloperProfile.user_id).where(DeveloperProfile.avatar_media_id == media_id, DeveloperProfile.visibility == "public", DeveloperProfile.moderation_restricted.is_(False), User.status == "active")) if not project and not admin and not (user and user.id == asset.owner_id) else None
            allowed = admin or (can_view_project(db, settings, project, getattr(user,"id",None)) if project else bool(public_avatar or user and user.id == asset.owner_id))
            if not allowed:
                raise HTTPException(404, "not_found")
            stream = open_media(settings, asset.storage_key)
        return PrivateFileResponse(stream, "image/webp", "inline")

    def admin_user(request, db, permission):
        user = require_member(request, db, settings)
        if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, permission):
            raise HTTPException(403, "forbidden")
        return user

    @router.get("/admin/developers")
    def admin_developers(request: Request):
        with factory() as db:
            admin_user(request, db, "content.read")
            page = page_number(request)
            query = select(DeveloperProfile).options(selectinload(DeveloperProfile.user).selectinload(User.profile))
            search = request.query_params.get("q", "").strip()[:100]
            visibility = request.query_params.get("visibility", "")
            if search:
                query = query.join(User, User.id == DeveloperProfile.user_id).join(UserProfile, UserProfile.user_id == User.id).where(or_(User.username.like(f"%{search}%"), UserProfile.display_name.like(f"%{search}%")))
            if visibility in {"public", "private"}:
                query = query.where(DeveloperProfile.visibility == visibility)
            total = db.scalar(select(func.count()).select_from(query.with_only_columns(DeveloperProfile.user_id).order_by().subquery())) or 0
            items = db.scalars(query.order_by(DeveloperProfile.updated_at.desc(), DeveloperProfile.user_id.desc()).limit(settings.directory_page_size).offset((page - 1) * settings.directory_page_size)).all()
            return render_page(request, db, "content_admin.html", {"section": "developers", "items": items, "page": page, "total": total})

    @router.get("/admin/developers/{user_id}")
    def admin_developer_detail(request: Request, user_id: int):
        with factory() as db:
            admin_user(request, db, "content.read")
            profile = db.scalar(select(DeveloperProfile).options(selectinload(DeveloperProfile.user).selectinload(User.profile)).where(DeveloperProfile.user_id == user_id))
            if profile is None:
                raise HTTPException(404, "not_found")
            links = [link for link in db.scalars(select(DeveloperLink).where(DeveloperLink.user_id == user_id).order_by(DeveloperLink.sort_order)).all() if safe_url(link.url)]
            techs = db.scalars(select(Technology).join(DeveloperTechnology).where(DeveloperTechnology.user_id == user_id)).all()
            projects = db.scalars(project_query().where(Project.owner_id == user_id, Project.visibility == "public").order_by(Project.id.desc()).limit(settings.directory_page_size)).all()
            return render_page(request, db, "developer_detail.html", {"developer": profile, "links": links, "public_website": safe_url(profile.user.profile.website_url), "developer_techs": techs, "projects": projects, "project_technologies": technology_map(db, [item.id for item in projects]), "preview": True, "admin_view": True})

    @router.get("/admin/projects")
    def admin_projects(request: Request):
        with factory() as db:
            admin_user(request, db, "content.read")
            page = page_number(request)
            query = project_query(False)
            visibility = request.query_params.get("visibility", "")
            if visibility in {"public", "private"}:
                query = query.where(Project.visibility == visibility)
            total = db.scalar(select(func.count()).select_from(query.with_only_columns(Project.id).order_by().subquery())) or 0
            items = db.scalars(eager_projects(query).order_by(Project.updated_at.desc(), Project.id.desc()).limit(settings.directory_page_size).offset((page - 1) * settings.directory_page_size)).all()
            return render_page(request, db, "content_admin.html", {"section": "projects", "items": items, "page": page, "total": total})

    @router.get("/admin/projects/{project_id}")
    def admin_project_detail(request: Request, project_id: int):
        with factory() as db:
            admin_user(request, db, "content.read")
            project = db.scalar(project_query().where(Project.id == project_id))
            if project is None:
                raise HTTPException(404, "not_found")
            images = db.scalars(select(ProjectImage).options(selectinload(ProjectImage.media)).where(ProjectImage.project_id == project_id).order_by(ProjectImage.sort_order)).all()
            techs = db.scalars(select(Technology).join(ProjectTechnology).where(ProjectTechnology.project_id == project_id)).all()
            return render_page(request, db, "project_detail.html", {"project": project, "images": images, "project_techs": techs, "preview": True, "admin_view": True})

    def catalog_model(kind):
        if kind == "categories":
            return Category
        if kind == "technologies":
            return Technology
        raise HTTPException(404, "not_found")

    @router.get("/admin/catalog/{kind}")
    def catalog_list(request: Request, kind: str):
        model = catalog_model(kind)
        with factory() as db:
            user = admin_user(request, db, "catalog.read")
            page = page_number(request)
            query = select(model)
            search = request.query_params.get("q", "").strip()[:100]
            if search:
                query = query.where(model.name.like(f"%{search}%"))
            active = request.query_params.get("active", "")
            if active in {"0", "1"}:
                query = query.where(model.active.is_(active == "1"))
            total = db.scalar(select(func.count()).select_from(query.with_only_columns(model.id).order_by().subquery())) or 0
            items = db.scalars(query.order_by(model.sort_order, model.id).limit(settings.directory_page_size).offset((page - 1) * settings.directory_page_size)).all()
            return render_page(request, db, "catalog_admin.html", {"kind": kind, "items": items, "page": page, "total": total, "can_manage": has_permission(db, user.id, "catalog.manage")})

    @router.get("/admin/catalog/{kind}/new")
    def catalog_create_page(request: Request, kind: str):
        catalog_model(kind)
        with factory() as db:
            admin_user(request, db, "catalog.manage")
            return render_page(request, db, "catalog_form.html", {"kind": kind, "item": None, "technology_types": sorted(TECHNOLOGY_TYPES)})

    @router.get("/admin/catalog/{kind}/{item_id}/edit")
    def catalog_edit_page(request: Request, kind: str, item_id: int):
        model = catalog_model(kind)
        with factory() as db:
            admin_user(request, db, "catalog.manage")
            item = db.get(model, item_id)
            if item is None:
                raise HTTPException(404, "not_found")
            return render_page(request, db, "catalog_form.html", {"kind": kind, "item": item, "technology_types": sorted(TECHNOLOGY_TYPES)})

    async def catalog_save(request, kind, item_id=None):
        model = catalog_model(kind)
        form = await request.form()
        require_csrf(request, form)
        def save():
            with factory.begin() as db:
                user = admin_user(request, db, "catalog.manage")
                item = db.get(model, item_id) if item_id else model()
                if item_id and item is None:
                    raise HTTPException(404, "not_found")
                name = text_field(form, "name", 100, True)
                slug = text_field(form, "slug", 100, True)
                if SLUG.fullmatch(slug) is None or len(slug) < 3:
                    raise HTTPException(422, "invalid_slug")
                if item_id and slug != item.slug:
                    raise HTTPException(422, "slug_locked_catalog")
                order = str(form.get("sort_order", "0"))
                if not order.isdigit() or int(order) > 100000:
                    raise HTTPException(422, "invalid_input")
                item.name = name
                item.slug = slug
                item.description = text_field(form, "description", 2000)
                item.sort_order = int(order)
                item.updated_at = utcnow()
                if kind == "technologies":
                    type_value = str(form.get("kind", ""))
                    if type_value not in TECHNOLOGY_TYPES:
                        raise HTTPException(422, "invalid_input")
                    item.kind = type_value
                    item.website_url = valid_url(form.get("website_url"))
                else:
                    icon = text_field(form, "icon", 40)
                    if icon and icon not in {"code", "dashboard", "shield", "settings", "search", "globe"}:
                        raise HTTPException(422, "invalid_input")
                    item.icon = icon or None
                if not item_id:
                    item.active = True
                    item.created_at = utcnow()
                    db.add(item)
                    db.flush()
                db.add(AuditLog(actor_id=user.id, action=f"catalog.{kind}.saved", target_type=kind, target_id=item.id))
        try:
            await run_in_threadpool(save)
        except IntegrityError as exc:
            raise HTTPException(409, "duplicate_slug") from exc
        return RedirectResponse(f"/admin/catalog/{kind}?notice=saved", 303)

    @router.post("/admin/catalog/{kind}/new")
    async def catalog_create(request: Request, kind: str):
        return await catalog_save(request, kind)

    @router.post("/admin/catalog/{kind}/{item_id}/edit")
    async def catalog_edit(request: Request, kind: str, item_id: int):
        return await catalog_save(request, kind, item_id)

    @router.post("/admin/catalog/{kind}/{item_id}/status")
    async def catalog_status(request: Request, kind: str, item_id: int):
        model = catalog_model(kind)
        form = await request.form()
        require_csrf(request, form)
        value = str(form.get("active", ""))
        if value not in {"0", "1"}:
            raise HTTPException(422, "invalid_input")
        def save():
            with factory.begin() as db:
                user = admin_user(request, db, "catalog.manage")
                item = db.get(model, item_id)
                if item is None:
                    raise HTTPException(404, "not_found")
                item.active = value == "1"
                item.updated_at = utcnow()
                db.add(AuditLog(actor_id=user.id, action=f"catalog.{kind}.status", target_type=kind, target_id=item.id))
        await run_in_threadpool(save)
        return RedirectResponse(f"/admin/catalog/{kind}", 303)

    @router.post("/admin/catalog/{kind}/{item_id}/delete")
    async def catalog_delete(request: Request, kind: str, item_id: int):
        model = catalog_model(kind)
        form = await request.form()
        require_csrf(request, form)
        def remove():
            with factory.begin() as db:
                user = admin_user(request, db, "catalog.manage")
                item = db.get(model, item_id)
                if item is None:
                    raise HTTPException(404, "not_found")
                if kind == "categories":
                    used = db.scalar(select(Project.id).where(Project.category_id == item_id))
                else:
                    used = db.scalar(select(ProjectTechnology.project_id).where(ProjectTechnology.technology_id == item_id))
                    used = used or db.scalar(select(DeveloperTechnology.user_id).where(DeveloperTechnology.technology_id == item_id))
                if used:
                    raise HTTPException(409, "catalog_in_use")
                db.delete(item)
                db.add(AuditLog(actor_id=user.id, action=f"catalog.{kind}.deleted", target_type=kind, target_id=item_id))
        try:
            await run_in_threadpool(remove)
        except IntegrityError as exc:
            raise HTTPException(409, "catalog_in_use") from exc
        return RedirectResponse(f"/admin/catalog/{kind}", 303)

    return router
