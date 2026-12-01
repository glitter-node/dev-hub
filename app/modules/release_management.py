from app.core.collaboration import record_organization_activity, delegated, can_view_project, ownership, personal_owner
import logging
import heapq
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from starlette.concurrency import run_in_threadpool
from app.core.file_delivery import PrivateFileResponse
from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from starlette.datastructures import UploadFile

from app.core.models import AuditLog, DeveloperFollow, Project, Release, ReleaseAsset, ReleaseChangelog, ReleaseComment, ReleaseFileCleanup, ReleaseNotificationJob, SocialActivity, User, utcnow
from app.core.communication_notifications import process_release_job
from app.core.release_storage import delete_file, open_file, store_upload_sync
from app.core.moderation import record
from app.core.releases import CATEGORIES, external_url, latest_releases, may_view, normalize_version, public_release_query, render_notes, validate_type, version_key
from app.core.security import limit_request, require_csrf
from app.core.web import current_user, has_permission, render

logger = logging.getLogger(__name__)


def remove_release_rows(db, release):
    keys = db.scalars(select(ReleaseAsset.storage_key).where(ReleaseAsset.release_id == release.id, ReleaseAsset.storage_key.is_not(None))).all()
    for key in keys:
        db.add(ReleaseFileCleanup(storage_key=key))
    db.execute(delete(ReleaseAsset).where(ReleaseAsset.release_id == release.id))
    db.execute(delete(ReleaseChangelog).where(ReleaseChangelog.release_id == release.id))
    db.execute(delete(SocialActivity).where(SocialActivity.release_id == release.id))
    db.delete(release)
    db.flush()
    return keys


def remove_project_releases(db, project_id):
    keys = []
    for release in db.scalars(select(Release).where(Release.project_id == project_id).with_for_update()).all():
        keys.extend(remove_release_rows(db, release))
    return keys


def cleanup_keys(factory, settings, keys):
    for key in keys:
        with factory.begin() as db:
            pending = db.scalar(select(ReleaseFileCleanup).where(ReleaseFileCleanup.storage_key == key).with_for_update())
            if pending is None:
                continue
            if db.scalar(select(ReleaseAsset.id).where(ReleaseAsset.storage_key == key)) is not None:
                logger.warning("Release file cleanup skipped for referenced asset")
                continue
            try:
                delete_file(settings, key)
            except (OSError, HTTPException):
                logger.warning("Release file cleanup pending")
                continue
            db.delete(pending)


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    def page_value(request):
        raw = request.query_params.get("page", "1")
        return max(1, min(int(raw), 10000)) if raw.isdigit() and len(raw) <= 8 else 1

    def asset_counts(db, releases, owner=False):
        ids = [item.id for item in releases]
        query = select(ReleaseAsset.release_id, func.count(ReleaseAsset.id)).where(ReleaseAsset.release_id.in_(ids))
        if not owner:
            query = query.where(ReleaseAsset.restricted.is_(False))
        return dict(db.execute(query.group_by(ReleaseAsset.release_id)).all()) if ids else {}

    def member(request, db):
        user, _ = current_user(request, db, settings)
        if user is None:
            raise HTTPException(401, "login_required")
        return user

    def project_for_owner(db, project_id, user):
        project = db.scalar(select(Project).options(selectinload(Project.owner).selectinload(User.profile)).where(Project.id == project_id).with_for_update())
        if not delegated(db, settings, project, user.id, "release_manager", True):
            raise HTTPException(404, "not_found")
        return project

    def release_for_owner(db, project_id, release_id, user, lock=False):
        project = project_for_owner(db, project_id, user)
        query = select(Release).where(Release.id == release_id, Release.project_id == project.id)
        release = db.scalar(query.with_for_update() if lock else query)
        if release is None:
            raise HTTPException(404, "not_found")
        return project, release

    def public_project(db, request, username, slug):
        project = db.scalar(select(Project).options(selectinload(Project.owner).selectinload(User.profile)).join(User, User.id == Project.owner_id).where(User.username == username, Project.slug == slug))
        viewer, _ = current_user(request,db,settings)
        if not can_view_project(db,settings,project,getattr(viewer,"id",None)) or project.visibility != "public" and not settings.collaboration_enabled:
            raise HTTPException(404, "not_found")
        return project

    def release_page(request, db, project, release, owner=False, admin_view=False):
        asset_query = select(ReleaseAsset).where(ReleaseAsset.release_id == release.id)
        if not owner and not admin_view:
            asset_query = asset_query.where(ReleaseAsset.restricted.is_(False))
        assets = db.scalars(asset_query.order_by(ReleaseAsset.sort_order, ReleaseAsset.id).limit(100)).all()
        changes = db.scalars(select(ReleaseChangelog).where(ReleaseChangelog.release_id == release.id).order_by(ReleaseChangelog.sort_order, ReleaseChangelog.id).limit(100)).all()
        siblings = heapq.nlargest(5, db.scalars(select(Release).where(Release.project_id == project.id, Release.id != release.id, Release.status.in_(("published", "archived")), Release.visibility == "public", Release.restricted.is_(False)).execution_options(yield_per=200)), key=lambda item: (version_key(item.version), item.published_at or datetime.min, item.id))
        viewer, _ = current_user(request, db, settings)
        recent_comments = db.scalars(select(ReleaseComment).where(ReleaseComment.release_id == release.id, ReleaseComment.root_id.is_(None)).order_by(ReleaseComment.id.desc()).limit(3)).all() if not admin_view and settings.communication_enabled and settings.release_comments_enabled and release.status in {"published", "archived"} and not release.restricted else []
        permissions = {key: bool(viewer and has_permission(db, viewer.id, key)) for key in ("users.read", "roles.read", "audit.read", "content.read", "catalog.read", "social.read", "release.manage")}
        return render(templates, request, settings, db, "release_detail.html", {"project": project, "release": release, "assets": assets, "changes": changes, "previous": siblings, "recent_comments": recent_comments, "rendered_notes": render_notes(release.notes), "owner_view": owner, "admin_view": admin_view, "admin_section": "releases", "admin_permissions": permissions, "page_title": release.title})

    @router.get("/projects/{username}/{slug}/releases")
    def public_list(request: Request, username: str, slug: str):
        with factory() as db:
            project = public_project(db, request, username, slug)
            page = page_value(request)
            query = select(Release).where(Release.project_id == project.id, Release.status.in_(("published","archived")), Release.visibility == "public", Release.restricted.is_(False))
            total = db.scalar(select(func.count()).select_from(query.with_only_columns(Release.id).subquery())) or 0
            releases = db.scalars(query.order_by(Release.published_at.desc(), Release.id.desc()).limit(20).offset((page - 1) * 20)).all()
            stable, prerelease = latest_releases(db.scalars(query.where(Release.status == "published").order_by(Release.published_at.desc(), Release.id.desc()).execution_options(yield_per=200)))
            return render(templates, request, settings, db, "release_list.html", {"project": project, "releases": releases, "asset_counts": asset_counts(db, releases), "latest_stable": stable, "latest_prerelease": prerelease, "page": page, "total": total, "page_size": 20})

    @router.get("/projects/{username}/{slug}/releases/{release_id}")
    def public_detail(request: Request, username: str, slug: str, release_id: int):
        with factory() as db:
            project = public_project(db, request, username, slug)
            release = db.scalar(select(Release).where(Release.project_id == project.id, Release.id == release_id, Release.status.in_(("published","archived")), Release.visibility == "public", Release.restricted.is_(False)))
            if release is None:
                raise HTTPException(404, "not_found")
            return release_page(request, db, project, release)

    @router.get("/dashboard/projects/{project_id}/releases")
    def owner_list(request: Request, project_id: int):
        with factory() as db:
            user = member(request, db)
            project = project_for_owner(db, project_id, user)
            page = page_value(request)
            query = select(Release).where(Release.project_id == project.id)
            total = db.scalar(select(func.count(Release.id)).where(Release.project_id == project.id)) or 0
            total_downloads = db.scalar(select(func.coalesce(func.sum(Release.downloads), 0)).where(Release.project_id == project.id)) or 0
            releases = db.scalars(query.order_by(Release.created_at.desc(), Release.id.desc()).limit(20).offset((page - 1) * 20)).all()
            return render(templates, request, settings, db, "release_list.html", {"project": project, "releases": releases, "asset_counts": asset_counts(db, releases, True), "owner_view": True, "total_downloads": total_downloads, "page": page, "total": total, "page_size": 20})

    @router.get("/dashboard/projects/{project_id}/releases/create")
    def create_page(request: Request, project_id: int):
        with factory() as db:
            user = member(request, db)
            project = project_for_owner(db, project_id, user)
            return render(templates, request, settings, db, "release_form.html", {"project": project, "release": None, "form_values": {}, "release_types": sorted(("stable", "pre_release", "beta", "release_candidate"))})

    def fields(form, existing=None):
        version = normalize_version(form.get("version"))
        kind = str(form.get("release_type", ""))
        validate_type(version, kind)
        if existing and existing.status != "draft" and (version != existing.version or kind != existing.release_type):
            raise HTTPException(409, "release_published_immutable")
        title = str(form.get("title", "")).strip()
        summary = str(form.get("summary", "")).strip()
        notes = str(form.get("notes", "")).strip()
        visibility = str(form.get("visibility", "public"))
        if not title or len(title) > 160 or len(summary) > 500 or len(notes) > 50000 or visibility not in {"public", "private"}:
            raise HTTPException(422, "invalid_input")
        return {"version": version, "release_type": kind, "title": title, "summary": summary, "notes": notes, "visibility": visibility}

    @router.post("/dashboard/projects/{project_id}/releases/create")
    async def create(request: Request, project_id: int):
        form = await request.form()
        require_csrf(request, form)
        try:
            with factory.begin() as db:
                user = member(request, db)
                project_for_owner(db, project_id, user)
                values = fields(form)
                release = Release(project_id=project_id, created_by=user.id, updated_by=user.id, **values)
                db.add(release)
                db.flush()
                release_id = release.id
        except (HTTPException, IntegrityError) as exc:
            with factory() as db:
                user = member(request, db)
                project = project_for_owner(db, project_id, user)
                error = exc.detail if isinstance(exc, HTTPException) else "release_duplicate_version"
                status = exc.status_code if isinstance(exc, HTTPException) else 409
                return render(templates, request, settings, db, "release_form.html", {"project": project, "release": None, "form_values": form, "error": error, "release_types": sorted(("stable", "pre_release", "beta", "release_candidate"))}, status)
        return RedirectResponse(f"/dashboard/projects/{project_id}/releases/{release_id}", 303)

    @router.post("/dashboard/projects/{project_id}/releases/preview")
    async def new_preview(request: Request, project_id: int):
        form = await request.form()
        require_csrf(request, form)
        with factory() as db:
            user = member(request, db)
            project_for_owner(db, project_id, user)
            return render(templates, request, settings, db, "release_preview.html", {"rendered_notes": render_notes(str(form.get("notes", ""))[:50000]), "project_id": project_id, "release_id": None})

    @router.get("/dashboard/projects/{project_id}/releases/{release_id}")
    def owner_detail(request: Request, project_id: int, release_id: int):
        with factory() as db:
            user = member(request, db)
            project, release = release_for_owner(db, project_id, release_id, user)
            return release_page(request, db, project, release, owner=True)

    @router.get("/dashboard/projects/{project_id}/releases/{release_id}/edit")
    def edit_page(request: Request, project_id: int, release_id: int):
        with factory() as db:
            user = member(request, db)
            project, release = release_for_owner(db, project_id, release_id, user)
            return render(templates, request, settings, db, "release_form.html", {"project": project, "release": release, "form_values": {}, "release_types": sorted(("stable", "pre_release", "beta", "release_candidate"))})

    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/edit")
    async def edit(request: Request, project_id: int, release_id: int):
        form = await request.form()
        require_csrf(request, form)
        try:
            with factory.begin() as db:
                user = member(request, db)
                project, release = release_for_owner(db, project_id, release_id, user, True)
                values = fields(form, release)
                for key, value in values.items():
                    setattr(release, key, value)
                release.updated_by = user.id
                release.updated_at = utcnow()
        except (HTTPException, IntegrityError) as exc:
            with factory() as db:
                user = member(request, db)
                project, release = release_for_owner(db, project_id, release_id, user)
                error = exc.detail if isinstance(exc, HTTPException) else "release_duplicate_version"
                status = exc.status_code if isinstance(exc, HTTPException) else 409
                return render(templates, request, settings, db, "release_form.html", {"project": project, "release": release, "form_values": form, "error": error, "release_types": sorted(("stable", "pre_release", "beta", "release_candidate"))}, status)
        return RedirectResponse(f"/dashboard/projects/{project_id}/releases/{release_id}", 303)

    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/preview")
    async def preview(request: Request, project_id: int, release_id: int):
        form = await request.form()
        require_csrf(request, form)
        with factory() as db:
            user = member(request, db)
            release_for_owner(db, project_id, release_id, user)
            return render(templates, request, settings, db, "release_preview.html", {"rendered_notes": render_notes(str(form.get("notes", ""))[:50000]), "project_id": project_id, "release_id": release_id})

    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/publish")
    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/archive")
    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/delete")
    async def transition(request: Request, project_id: int, release_id: int):
        action = request.url.path.rsplit("/", 1)[-1]
        form = await request.form()
        require_csrf(request, form)
        if str(form.get("confirm", "")) != action:
            raise HTTPException(422, "release_confirmation_invalid")
        keys = []
        with factory.begin() as db:
            user = member(request, db)
            project, release = release_for_owner(db, project_id, release_id, user, True)
            if action == "publish" and release.status == "draft":
                release.status = "published"
                release.published_at = utcnow()
                if project.visibility == "public" and release.visibility == "public" and not release.restricted:
                    db.add(SocialActivity(actor_id=user.id, project_id=project.id, release_id=release.id, event_type="release.published"))
                    if settings.communication_enabled and settings.notifications_enabled and not ownership(db,project):
                        last_follower = db.scalar(select(func.max(DeveloperFollow.id)).where(DeveloperFollow.following_id == personal_owner(project))) or 0
                        db.add(ReleaseNotificationJob(release_id=release.id, last_follow_id=0, max_follow_id=last_follower, completed=False))
                        db.flush()
                        process_release_job(db, settings, release.id)
            elif action == "archive" and release.status == "published":
                release.status = "archived"
            elif action == "delete" and release.status == "draft":
                keys = remove_release_rows(db, release)
            else:
                raise HTTPException(409, "release_invalid_transition")
            db.add(AuditLog(actor_id=user.id, action=f"release.{action}", target_type="release", target_id=release_id))
            record_organization_activity(db, project, user.id, "release_" + action)
        cleanup_keys(factory, settings, keys)
        return RedirectResponse(f"/dashboard/projects/{project_id}/releases", 303)

    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/changelog")
    async def add_change(request: Request, project_id: int, release_id: int):
        form = await request.form()
        require_csrf(request, form)
        category = str(form.get("category", "")).lower()
        description = str(form.get("description", "")).strip()
        if category not in CATEGORIES or not description or len(description) > 1000:
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            user = member(request, db)
            _, release = release_for_owner(db, project_id, release_id, user, True)
            if release.status != "draft":
                raise HTTPException(409, "release_published_immutable")
            count = db.scalar(select(func.count(ReleaseChangelog.id)).where(ReleaseChangelog.release_id == release.id)) or 0
            if count >= 100:
                raise HTTPException(422, "release_limit_reached")
            db.add(ReleaseChangelog(release_id=release.id, category=category, description=description, sort_order=count))
        return RedirectResponse(f"/dashboard/projects/{project_id}/releases/{release_id}", 303)

    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/changelog/{change_id}/delete")
    async def delete_change(request: Request, project_id: int, release_id: int, change_id: int):
        require_csrf(request, await request.form())
        with factory.begin() as db:
            user = member(request, db)
            _, release = release_for_owner(db, project_id, release_id, user, True)
            if release.status != "draft":
                raise HTTPException(409, "release_published_immutable")
            item = db.scalar(select(ReleaseChangelog).where(ReleaseChangelog.id == change_id, ReleaseChangelog.release_id == release.id))
            if item is None:
                raise HTTPException(404, "not_found")
            db.delete(item)
        return RedirectResponse(f"/dashboard/projects/{project_id}/releases/{release_id}", 303)

    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/assets/external")
    async def add_external(request: Request, project_id: int, release_id: int):
        form = await request.form()
        require_csrf(request, form)
        name = str(form.get("display_name", "")).strip()
        url = external_url(form.get("external_url"))
        if not name or len(name) > 160:
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            user = member(request, db)
            _, release = release_for_owner(db, project_id, release_id, user, True)
            if release.status != "draft":
                raise HTTPException(409, "release_published_immutable")
            count = db.scalar(select(func.count(ReleaseAsset.id)).where(ReleaseAsset.release_id == release.id)) or 0
            if count >= settings.release_max_assets:
                raise HTTPException(422, "release_limit_reached")
            db.add(ReleaseAsset(release_id=release.id, kind="external", display_name=name, external_url=url, sort_order=count))
        return RedirectResponse(f"/dashboard/projects/{project_id}/releases/{release_id}", 303)

    def upload_asset(request, project_id, release_id, uploaded):
        with factory.begin() as db:
            user = member(request, db)
            _, release = release_for_owner(db, project_id, release_id, user, True)
            if release.status != "draft":
                raise HTTPException(409, "release_published_immutable")
            limit_request(db, f"release-upload:{user.id}", 30, 3600)
        key = None
        try:
            key, name, size, checksum = store_upload_sync(settings, uploaded)
            with factory.begin() as db:
                user = member(request, db)
                _, release = release_for_owner(db, project_id, release_id, user, True)
                if release.status != "draft":
                    raise HTTPException(409, "release_published_immutable")
                count, total = db.execute(select(func.count(ReleaseAsset.id), func.coalesce(func.sum(ReleaseAsset.file_size), 0)).where(ReleaseAsset.release_id == release.id)).one()
                if count >= settings.release_max_assets or total + size > settings.release_max_total_bytes:
                    raise HTTPException(422, "release_limit_reached")
                db.add(ReleaseAsset(release_id=release.id, kind="internal", display_name=name, original_name=name, storage_key=key, media_type=uploaded.content_type, file_size=size, sha256=checksum, sort_order=count))
                db.flush()
        except BaseException:
            if key:
                try:
                    delete_file(settings, key)
                except (OSError, HTTPException):
                    logger.warning("Release upload cleanup pending")
                    with factory.begin() as db:
                        db.add(ReleaseFileCleanup(storage_key=key))
            raise

    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/assets/upload")
    async def upload(request: Request, project_id: int, release_id: int):
        if not settings.release_upload_enabled:
            raise HTTPException(503, "release_upload_disabled")
        async with request.form(max_files=1, max_fields=10, max_part_size=4096) as form:
            require_csrf(request, form)
            uploaded = form.get("asset")
            if not isinstance(uploaded, UploadFile):
                raise HTTPException(422, "release_invalid_file")
            await run_in_threadpool(upload_asset, request, project_id, release_id, uploaded)
        return RedirectResponse(f"/dashboard/projects/{project_id}/releases/{release_id}", 303)

    @router.post("/dashboard/projects/{project_id}/releases/{release_id}/assets/{asset_id}/delete")
    async def delete_asset(request: Request, project_id: int, release_id: int, asset_id: int):
        require_csrf(request, await request.form())
        key = None
        with factory.begin() as db:
            user = member(request, db)
            _, release = release_for_owner(db, project_id, release_id, user, True)
            if release.status != "draft":
                raise HTTPException(409, "release_published_immutable")
            asset = db.scalar(select(ReleaseAsset).where(ReleaseAsset.id == asset_id, ReleaseAsset.release_id == release.id))
            if asset is None:
                raise HTTPException(404, "not_found")
            key = asset.storage_key
            if key:
                db.add(ReleaseFileCleanup(storage_key=key))
            db.delete(asset)
        cleanup_keys(factory, settings, [key] if key else [])
        return RedirectResponse(f"/dashboard/projects/{project_id}/releases/{release_id}", 303)

    def authorized_asset(db, request, asset_id):
        asset = db.get(ReleaseAsset, asset_id)
        release = db.get(Release, asset.release_id) if asset else None
        project = db.get(Project, release.project_id) if release else None
        viewer, _ = current_user(request, db, settings)
        admin = bool(viewer and has_permission(db, viewer.id, "admin.access") and has_permission(db, viewer.id, "content.read"))
        if not (may_view(release, project, viewer, admin, db, settings)) or release.status == "draft" or release.restricted or asset.restricted:
            raise HTTPException(404, "not_found")
        return asset, release

    @router.get("/release-assets/{asset_id}/download")
    def download(request: Request, asset_id: int):
        if not settings.release_download_enabled:
            raise HTTPException(503, "release_download_disabled")
        stream = None
        try:
            with factory.begin() as db:
                asset, release = authorized_asset(db, request, asset_id)
                if asset.kind != "internal" or not asset.storage_key:
                    raise HTTPException(404, "not_found")
                stream = open_file(settings, asset.storage_key)
                limit_request(db, f"release-download:{getattr(request.state, 'client_ip', 'unknown')}", 120, 3600)
                db.execute(update(ReleaseAsset).where(ReleaseAsset.id == asset.id).values(downloads=ReleaseAsset.downloads + 1))
                db.execute(update(Release).where(Release.id == release.id).values(downloads=Release.downloads + 1))
                filename = re_safe_filename(asset.original_name or "download")
        except Exception:
            if stream is not None:
                stream.close()
            raise
        return PrivateFileResponse(stream, "application/octet-stream", f'attachment; filename="{filename}"')

    @router.get("/release-assets/{asset_id}/external")
    def external(request: Request, asset_id: int):
        with factory.begin() as db:
            asset, _ = authorized_asset(db, request, asset_id)
            if asset.kind != "external":
                raise HTTPException(404, "not_found")
            url = external_url(asset.external_url)
            limit_request(db, f"release-external:{getattr(request.state, 'client_ip', 'unknown')}", 120, 3600)
            db.execute(update(ReleaseAsset).where(ReleaseAsset.id == asset.id).values(clicks=ReleaseAsset.clicks + 1))
        return RedirectResponse(url, 303, headers={"Referrer-Policy": "no-referrer", "Cache-Control": "no-store"})

    @router.get("/admin/releases")
    def admin_list(request: Request):
        with factory() as db:
            user = member(request, db)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "content.read"):
                raise HTTPException(403, "forbidden")
            page = page_value(request)
            query = select(Release).join(Project, Project.id == Release.project_id).join(User, User.id == Project.owner_id)
            status = request.query_params.get("status", "")
            if status in {"draft", "published", "archived"}:
                query = query.where(Release.status == status)
            kind = request.query_params.get("type", "")
            if kind in {"stable", "pre_release", "beta", "release_candidate"}:
                query = query.where(Release.release_type == kind)
            asset_kind = request.query_params.get("asset", "")
            if asset_kind in {"internal", "external"}:
                query = query.where(select(ReleaseAsset.id).where(ReleaseAsset.release_id == Release.id, ReleaseAsset.kind == asset_kind).exists())
            project_id = request.query_params.get("project", "")
            if project_id.isdigit() and len(project_id) <= 18:
                query = query.where(Project.id == int(project_id))
            term = request.query_params.get("q", "")[:100].strip()
            if term:
                pattern = f"%{term.replace('%', '').replace('_', '')}%"
                query = query.where(or_(User.username.like(pattern), Project.name.like(pattern), Release.version.like(pattern), Release.title.like(pattern)))
            total = db.scalar(select(func.count()).select_from(query.with_only_columns(Release.id).subquery())) or 0
            items = db.scalars(query.options(selectinload(Release.project).selectinload(Project.owner)).order_by(Release.created_at.desc(), Release.id.desc()).limit(20).offset((page - 1) * 20)).all()
            permissions = {key: has_permission(db, user.id, key) for key in ("users.read", "roles.read", "audit.read", "content.read", "catalog.read", "social.read", "release.manage")}
            return render(templates, request, settings, db, "release_admin.html", {"items": items, "total": total, "page": page, "page_size": 20, "admin_section": "releases", "admin_permissions": permissions, "term": term, "status": status, "kind": kind, "asset_kind": asset_kind, "project_filter": project_id})

    @router.get("/admin/releases/{release_id}")
    def admin_detail(request: Request, release_id: int):
        with factory() as db:
            user = member(request, db)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "content.read"):
                raise HTTPException(403, "forbidden")
            release = db.get(Release, release_id)
            project = db.scalar(select(Project).options(selectinload(Project.owner).selectinload(User.profile)).where(Project.id == release.project_id)) if release else None
            if project is None:
                raise HTTPException(404, "not_found")
            return release_page(request, db, project, release, admin_view=True)

    @router.post("/admin/releases/{release_id}/restrict")
    async def admin_restrict(request: Request, release_id: int):
        form = await request.form()
        require_csrf(request, form)
        reason = str(form.get("reason", "")).strip()
        value = str(form.get("restricted", ""))
        if not reason or len(reason) > 500 or "\x00" in reason or value not in {"0", "1"}:
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            user = member(request, db)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "release.manage"):
                raise HTTPException(403, "forbidden")
            release = db.get(Release, release_id, with_for_update=True)
            if release is None:
                raise HTTPException(404, "not_found")
            changed = release.restricted != (value == "1")
            release.restricted = value == "1"
            release.restriction_reason = reason
            if settings.moderation_enabled and changed:
                record(db, user.id, "release", release.id, "restrict" if release.restricted else "restore", reason, release.created_by)
            db.add(AuditLog(actor_id=user.id, action="release.restriction.updated", target_type="release", target_id=release.id, details=reason))
        return RedirectResponse(f"/admin/releases/{release_id}", 303)

    @router.post("/admin/releases/{release_id}/assets/{asset_id}/restrict")
    async def admin_asset_restrict(request: Request, release_id: int, asset_id: int):
        form = await request.form()
        require_csrf(request, form)
        reason = str(form.get("reason", "")).strip()
        value = str(form.get("restricted", ""))
        if not reason or len(reason) > 500 or "\x00" in reason or value not in {"0", "1"}:
            raise HTTPException(422, "invalid_input")
        with factory.begin() as db:
            user = member(request, db)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "release.manage"):
                raise HTTPException(403, "forbidden")
            asset = db.scalar(select(ReleaseAsset).where(ReleaseAsset.id == asset_id, ReleaseAsset.release_id == release_id).with_for_update())
            if asset is None:
                raise HTTPException(404, "not_found")
            changed = asset.restricted != (value == "1")
            asset.restricted = value == "1"
            asset.restriction_reason = reason
            if settings.moderation_enabled and changed:
                record(db, user.id, "release_asset", asset.id, "restrict" if asset.restricted else "restore", reason, asset.release.created_by)
            db.add(AuditLog(actor_id=user.id, action="release.asset.restriction.updated", target_type="release_asset", target_id=asset.id, details=reason))
        return RedirectResponse(f"/admin/releases/{release_id}", 303)

    @router.post("/admin/releases/{release_id}/delete")
    async def admin_delete(request: Request, release_id: int):
        form = await request.form()
        require_csrf(request, form)
        reason = str(form.get("reason", "")).strip()
        if str(form.get("confirm", "")) != "delete" or not reason or len(reason) > 500:
            raise HTTPException(422, "release_confirmation_invalid")
        with factory.begin() as db:
            user = member(request, db)
            if not has_permission(db, user.id, "admin.access") or not has_permission(db, user.id, "release.manage"):
                raise HTTPException(403, "forbidden")
            release = db.get(Release, release_id, with_for_update=True)
            if release is None:
                raise HTTPException(404, "not_found")
            keys = remove_release_rows(db, release)
            db.add(AuditLog(actor_id=user.id, action="release.admin.deleted", target_type="release", target_id=release_id, details=reason))
        cleanup_keys(factory, settings, keys)
        return RedirectResponse("/admin/releases", 303)

    return router


def re_safe_filename(value):
    safe = "".join(char for char in value if char.isascii() and (char.isalnum() or char in "._-"))[:120]
    return safe if safe and safe not in {".", ".."} else "download"
