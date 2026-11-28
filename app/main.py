import os
import re
import json
import html as html_lib
import logging
import threading
import asyncio
from xml.etree import ElementTree
from urllib.parse import urlsplit

from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network
from contextlib import asynccontextmanager
from pathlib import Path
from collections.abc import Iterable

from fastapi import HTTPException, FastAPI, Request
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    PlainTextResponse,
    Response,
)
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.openapi.docs import get_swagger_ui_html
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.cors import CORSMiddleware
from sqlalchemy.orm import selectinload, sessionmaker
from sqlalchemy import func, select

import _conf_ as const

from app.core.config import get_settings
from app.core.database import make_engine, check_database
from app.core.security_headers import SecurityHeadersMiddleware, apply_security_headers, docs_csp
from app.core.theme import parse_theme_hue
from app.core.web import CATALOG, current_user, has_permission, locale_for, render, LANGUAGES
from app.core.models import Category, DeveloperProfile, Project, ProjectLike, Technology, User
from app.core.security import require_csrf
from app.modules.auth import setup as auth_router
from app.modules.accounts import setup as accounts_router
from app.modules.developer_projects import setup as developer_projects_router, technology_map
from app.modules.discovery_social import setup as discovery_social_router


ROOT = Path(__file__).resolve().parent

logger = logging.getLogger(__name__)

INTERNAL_IP_RANGES = (
    ip_network("127.0.0.0/8"),
    ip_network("10.11.12.0/24"),
    ip_network("::1/128"),
)

_BLOCKS_LOCK = threading.Lock()
_BLOCKS_MTIME = None
BLOCKED_NETS = ()

_DENY_RE = re.compile(
    r"""
    (?ix)
    (?:
        ^/(?:app|venv|\.venv|\.vscode)(?:/|$)
      | ^/data/config(?:/|$)
      | (?:^|/)
        (?:
            \.env(?:\.[^/]+)?
          | \.(?:git|hg|svn)(?:/|$)
          | \.(?:DS_Store|htaccess|htpasswd)$
          | \.aws/credentials$
          | \.ssh/(?:id_rsa|id_ed25519|authorized_keys|known_hosts)$
          | (?:_conf_|_config)\.py$
          | .*?\.(?:py|pyc|pyo)$
          | .*?\.(?:log|bak|old|swp|tmp|orig|save)$
          | .*?\~
          | .*?\.(?:sql|sqlite|sqlite3|db)$
          | .*?\.(?:pem|key|p12|pfx|kdbx)$
        )
        (?:$|/)
    )
    """.strip()
)


def normalize_client_ip(ip_str: str) -> IPv4Address | IPv6Address:
    if not isinstance(ip_str, str) or not ip_str or "%" in ip_str:
        raise ValueError("Invalid client IP")

    address = ip_address(ip_str)

    if isinstance(address, IPv6Address):
        if address.ipv4_mapped is not None:
            return address.ipv4_mapped

    return address


def _parse_nets(items: Iterable[str]):
    nets = set()

    for raw in items:
        if not isinstance(raw, str):
            raise ValueError("Blocklist entries must be strings")

        value = raw.replace("\ufeff", "").replace("\u200b", "").strip()

        if not value:
            raise ValueError("Empty blocklist entry")

        if "%" in value:
            raise ValueError("Scoped IP addresses are not allowed")

        network = ip_network(value, strict=True)

        if network.version == 6 and network.prefixlen >= 96:
            mapped = network.network_address.ipv4_mapped

            if mapped is not None:
                network = ip_network(
                    f"{mapped}/{network.prefixlen - 96}",
                    strict=True,
                )

        if network.prefixlen == 0:
            raise ValueError("Unrestricted network blocking is not allowed")

        nets.add(network)

    return tuple(
        sorted(
            nets,
            key=lambda net: (
                net.version,
                int(net.network_address),
                net.prefixlen,
            ),
        )
    )


def load_blocked_nets_from_json(path: str | os.PathLike):
    with open(path, "r", encoding="utf-8-sig") as file:
        entries = json.load(file)

    if not isinstance(entries, list):
        raise ValueError("Blocklist must be a JSON array")

    return _parse_nets(entries)


def _file_signature(path: Path):
    stat = path.stat()

    return (
        stat.st_mtime_ns,
        stat.st_size,
        stat.st_ino,
    )


def _load_blocks():
    items = const.BLOCK_IP

    if isinstance(items, (list, tuple)):
        return _parse_nets(items), None

    if not isinstance(items, (str, os.PathLike)):
        raise ValueError("Invalid blocklist configuration")

    path = Path(items)

    before = _file_signature(path)
    nets = load_blocked_nets_from_json(path)
    after = _file_signature(path)

    if before != after:
        raise RuntimeError("Blocklist changed during loading")

    return nets, after


def _refresh_blocks():
    global BLOCKED_NETS, _BLOCKS_MTIME

    nets, signature = _load_blocks()

    with _BLOCKS_LOCK:
        BLOCKED_NETS = nets
        _BLOCKS_MTIME = signature

    logger.info(
        "[block_ip] refreshed: entries=%d",
        len(nets),
    )


def _watch_blocks(
    stop_event: threading.Event,
    interval: int = 5,
):
    items = const.BLOCK_IP

    if isinstance(items, (list, tuple)):
        return

    path = Path(items)
    last_error = None

    while not stop_event.wait(interval):
        try:
            signature = _file_signature(path)

            with _BLOCKS_LOCK:
                current_signature = _BLOCKS_MTIME

            if signature != current_signature:
                _refresh_blocks()

            if last_error is not None:
                logger.info("[block_ip] watcher recovered")

            last_error = None

        except Exception as exc:
            error = (type(exc).__name__, str(exc))

            if error != last_error:
                logger.error(
                    "[block_ip] refresh failed: %s",
                    type(exc).__name__,
                )

                last_error = error


def _address_in_networks(address, networks) -> bool:
    mapped_address = None

    if isinstance(address, IPv4Address):
        mapped_address = IPv6Address(
            (0xFFFF << 32) | int(address)
        )

    for network in networks:
        if address.version == network.version:
            if address in network:
                return True

        elif mapped_address is not None and network.version == 6:
            if mapped_address in network:
                return True

    return False


def is_blocked_ip(ip_str: str) -> bool:
    address = normalize_client_ip(ip_str)

    with _BLOCKS_LOCK:
        networks = BLOCKED_NETS

    return _address_in_networks(address, networks)


def is_internal_ip(ip_str: str) -> bool:
    try:
        address = normalize_client_ip(ip_str)

        return _address_in_networks(
            address,
            INTERNAL_IP_RANGES,
        )

    except ValueError:
        return False


def is_trusted_bot(user_agent: str) -> bool:
    return bool(user_agent) and any(
        bot.lower() in user_agent.lower()
        for bot in const.TRUSTED_BOTS
    )


_RESTRICTED_RESOURCE_PATHS = frozenset((
    "/robots.txt",
    "/sitemap.xml",
    "/sitemap-content.xml",
))


def is_restricted_resource(path: str) -> bool:
    return path in _RESTRICTED_RESOURCE_PATHS


class SharedFaviconFiles(StaticFiles):
    async def get_response(self, path, scope):
        if scope["method"] not in ("GET", "HEAD"):
            return await super().get_response(path, scope)

        if path == "devhub-site.webmanifest":
            shared_manifest = (
                Path(const.TEMPLATES_CONTEXT["fav_vdi"]) / path
            )

            manifest = (
                shared_manifest
                if shared_manifest.is_file()
                else ROOT / "resources" / "devhub-site.webmanifest"
            )

            if manifest.is_file():
                return FileResponse(
                    manifest,
                    media_type="application/manifest+json",
                    headers={
                        "Cache-Control": "public, max-age=86400",
                    },
                )

        response = await super().get_response(path, scope)

        response.headers["Cache-Control"] = (
            "public, max-age=86400"
            if response.status_code in (200, 206, 304)
            else "no-store"
        )

        return response


async def validate_client_ip(request: Request, call_next):
    if request.client is None:
        return PlainTextResponse(
            "Client IP unavailable",
            status_code=400,
            headers={"Cache-Control": "no-store"},
        )

    try:
        address = normalize_client_ip(request.client.host)

    except ValueError:
        logger.warning("[block_ip] invalid client IP")

        return PlainTextResponse(
            "Invalid client IP",
            status_code=400,
            headers={"Cache-Control": "no-store"},
        )

    client_ip = str(address)
    request.state.client_ip = client_ip

    if is_blocked_ip(client_ip):
        logger.warning(
            "[block_ip] denied: ip=%s",
            client_ip,
        )

        return PlainTextResponse(
            "Forbidden",
            status_code=403,
            headers={"Cache-Control": "no-store"},
        )

    return await call_next(request)


async def deny_sensitive_paths(request: Request, call_next):
    path = request.url.path

    if _DENY_RE.search(path.rstrip("/")):
        logger.warning(
            "[sensitive_path] denied: ip=%s path=%r",
            getattr(request.state, "client_ip", "unknown"),
            path[:1024],
        )

        return PlainTextResponse(
            "Not Found",
            status_code=404,
            headers={"Cache-Control": "no-store"},
        )

    return await call_next(request)


async def verify_request(request: Request) -> bool:
    client_ip = getattr(request.state, "client_ip", None)

    if client_ip is None:
        raise HTTPException(
            status_code=400,
            detail="Client IP unavailable",
        )

    if is_blocked_ip(client_ip):
        return False

    if is_internal_ip(client_ip):
        return True

    user_agent = request.headers.get("user-agent", "")

    return is_trusted_bot(user_agent)


async def restrict_shared_resources(request: Request, call_next):
    path = request.url.path
    restricted = is_restricted_resource(path)

    if restricted and not await verify_request(request):
        logger.info(
            "[resource_access] denied: ip=%s path=%r",
            getattr(request.state, "client_ip", "unknown"),
            path[:1024],
        )

        return PlainTextResponse(
            "Not Found",
            status_code=404,
            headers={"Cache-Control": "no-store"},
        )

    response = await call_next(request)

    if restricted:
        response.headers["Cache-Control"] = (
            "private, no-store"
            if response.status_code < 400
            else "no-store"
        )

    return response


def create_app(settings=None):
    settings = settings or get_settings()
    factory = sessionmaker(expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(application):
        stop_event = threading.Event()
        watcher = None
        engine = None

        try:
            try:
                await asyncio.to_thread(_refresh_blocks)

            except Exception as exc:
                logger.error(
                    "[block_ip] initial load failed: %s",
                    type(exc).__name__,
                )

                raise RuntimeError(
                    "Initial blocklist loading failed"
                ) from exc

            engine = make_engine(settings)
            application.state.engine = engine
            factory.configure(bind=engine)

            if isinstance(const.BLOCK_IP, (str, os.PathLike)):
                watcher = threading.Thread(
                    target=_watch_blocks,
                    args=(stop_event, 5),
                    name="ip-blocklist-watcher",
                    daemon=True,
                )

                watcher.start()

                logger.info("[block_ip] watcher started")

            yield

        finally:
            stop_event.set()

            try:
                if watcher is not None and watcher.is_alive():
                    await asyncio.to_thread(watcher.join, 10)

                    if watcher.is_alive():
                        logger.warning(
                            "[block_ip] watcher shutdown timed out"
                        )
                    else:
                        logger.info("[block_ip] watcher stopped")

            finally:
                if engine is not None:
                    engine.dispose()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        debug=settings.app_debug,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    app.state.settings = settings

    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.allowed_hosts,
    )

    if settings.cors_enabled:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allowed_origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type"],
            allow_credentials=True,
        )

    app.mount(
        "/static/gimg/favicon",
        SharedFaviconFiles(
            directory=const.TEMPLATES_CONTEXT["fav_vdi"],
        ),
        name="shared_favicon",
    )

    app.mount(
        "/static",
        StaticFiles(directory=ROOT / "static"),
        name="static",
    )

    templates = Jinja2Templates(
        directory=ROOT / "templates"
    )

    templates.env.globals.update(const.TEMPLATES_CONTEXT)

    app.include_router(auth_router(templates, settings, factory))
    app.include_router(accounts_router(templates, settings, factory))
    app.include_router(developer_projects_router(templates, settings, factory))
    app.include_router(discovery_social_router(templates, settings, factory))

    @app.get("/about", include_in_schema=False)
    def about(request: Request):
        with factory() as db:
            return render(
                templates,
                request,
                settings,
                db,
                "page.html",
                {"kind": "about"},
            )

    docs_enabled = (
        settings.api_enabled
        and settings.api_docs_enabled
        and settings.api_openapi_enabled
    )

    if docs_enabled:
        def require_docs_access(request: Request, html: bool = False):
            if settings.api_docs_access == "public":
                return None

            if settings.api_docs_access != "admin":
                raise HTTPException(404)

            with factory() as db:
                user, _ = current_user(request, db, settings)

                if not user:
                    if html:
                        return RedirectResponse("/login", 303)

                    raise HTTPException(401, "login_required")

                if not has_permission(db, user.id, "admin.access"):
                    raise HTTPException(403, "forbidden")

            return None

        @app.get("/openapi.json", include_in_schema=False)
        def openapi_schema(request: Request):
            require_docs_access(request)
            return JSONResponse(app.openapi())

        @app.get("/docs", include_in_schema=False)
        def swagger_docs(request: Request):
            denial = require_docs_access(request, html=True)

            if denial is not None:
                return denial

            response = get_swagger_ui_html(
                openapi_url="/openapi.json",
                title=f"{settings.app_name} API",
                swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
                swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
                swagger_favicon_url="/static/favicon.svg",
            )

            body = bytes(response.body).decode("utf-8")
            result = HTMLResponse(body)

            request.state.docs_csp = docs_csp(body)

            return result

        if settings.api_redoc_enabled:
            @app.get("/redoc", include_in_schema=False)
            def redoc_docs(request: Request):
                denial = require_docs_access(request, html=True)

                if denial is not None:
                    return denial

                body = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>{settings.app_name} API</title><link rel="icon" href="/static/favicon.svg"></head><body><redoc spec-url="/openapi.json"></redoc><script src="https://cdn.jsdelivr.net/npm/redoc@2/bundles/redoc.standalone.js"></script></body></html>'

                result = HTMLResponse(body)

                request.state.docs_csp = docs_csp(body)

                return result

    @app.middleware("http")
    async def maintenance(request, call_next):
        if (
            settings.maintenance_mode
            and request.url.path not in ("/healthz", "/readyz")
        ):
            return PlainTextResponse(
                "Service unavailable",
                status_code=503,
                headers={"Cache-Control": "no-store"},
            )

        return await call_next(request)

    app.middleware("http")(restrict_shared_resources)
    app.middleware("http")(deny_sensitive_paths)
    app.middleware("http")(validate_client_ip)

    app.add_middleware(
        SecurityHeadersMiddleware,
        settings=settings,
    )

    @app.get("/", include_in_schema=False)
    def home(request: Request):
        with factory() as db:
            latest_query = select(Project).join(User, User.id == Project.owner_id).where(Project.visibility == "public", User.status == "active")
            latest_projects = db.scalars(latest_query.options(selectinload(Project.owner).selectinload(User.profile), selectinload(Project.category)).order_by(Project.published_at.desc(), Project.id.desc()).limit(6)).all()
            popular_counts = select(ProjectLike.project_id.label("project_id"), func.count(ProjectLike.id).label("like_count")).join(User, User.id == ProjectLike.user_id).where(User.status == "active").group_by(ProjectLike.project_id).subquery()
            popular_query = select(Project).join(User, User.id == Project.owner_id).outerjoin(popular_counts, popular_counts.c.project_id == Project.id).where(Project.visibility == "public", User.status == "active").order_by(func.coalesce(popular_counts.c.like_count, 0).desc(), Project.id.desc())
            popular_projects = db.scalars(popular_query.options(selectinload(Project.owner).selectinload(User.profile), selectinload(Project.category)).limit(6)).all()
            developers = db.scalars(select(DeveloperProfile).join(User, User.id == DeveloperProfile.user_id).where(DeveloperProfile.visibility == "public", User.status == "active").options(selectinload(DeveloperProfile.user).selectinload(User.profile)).order_by(DeveloperProfile.updated_at.desc(), DeveloperProfile.user_id.desc()).limit(6)).all()
            project_ids = list({item.id for item in latest_projects + popular_projects})
            return render(
                templates,
                request,
                settings,
                db,
                "page.html",
                {"kind": "home", "latest_projects": latest_projects, "popular_projects": popular_projects, "developers": developers, "project_technologies": technology_map(db, project_ids), "category_name": lambda category: category.name, "page_title": CATALOG[locale_for(request, settings, current_user(request, db, settings)[0])]["home"]},
            )

    @app.post("/locale/{locale}", include_in_schema=False)
    async def change_locale(request: Request, locale: str):
        form = await request.form()
        require_csrf(request, form)

        if (
            locale not in settings.app_supported_locales
            or locale not in LANGUAGES
        ):
            raise HTTPException(422, "invalid_input")

        def persist_locale():
            with factory.begin() as db:
                user, _ = current_user(request, db, settings)

                if user:
                    user.profile.locale = locale

        await run_in_threadpool(persist_locale)

        destination = str(form.get("next", "/"))
        parsed = urlsplit(destination)

        if (
            parsed.scheme
            or parsed.netloc
            or not destination.startswith("/")
            or destination.startswith("//")
            or "\\" in destination
        ):
            destination = "/"

        response = RedirectResponse(
            destination,
            status_code=303,
        )

        response.set_cookie(
            "devhub_locale",
            locale,
            secure=settings.app_env == "production",
            httponly=True,
            samesite="lax",
            max_age=31536000,
        )

        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            response.status_code = 204
            del response.headers["location"]
            response.headers["Cache-Control"] = "no-store"

            return response

        return response

    @app.post("/theme/{theme}", include_in_schema=False)
    async def change_theme(request: Request, theme: str):
        form = await request.form()
        require_csrf(request, form)

        if theme == "hue":
            values = form.getlist("hue")

            if len(values) != 1:
                raise HTTPException(422, "invalid_theme_color")

            raw_hue = values[0]

            if raw_hue == "default":
                hue = None

            else:
                try:
                    hue = parse_theme_hue(raw_hue)

                except ValueError:
                    raise HTTPException(
                        422,
                        "invalid_theme_color",
                    ) from None

            def persist_hue():
                with factory.begin() as db:
                    user, _ = current_user(request, db, settings)

                    if user:
                        user.profile.theme_hue = hue

            await run_in_threadpool(persist_hue)

            destination = str(form.get("next", "/"))
            parsed = urlsplit(destination)

            if (
                parsed.scheme
                or parsed.netloc
                or not destination.startswith("/")
                or destination.startswith("//")
                or "\\" in destination
            ):
                destination = "/"

            response = RedirectResponse(
                destination,
                status_code=303,
            )

            if hue is None:
                response.delete_cookie(
                    "devhub_hue",
                    path="/",
                )

            else:
                response.set_cookie(
                    "devhub_hue",
                    str(hue),
                    secure=settings.app_env == "production",
                    httponly=True,
                    samesite="lax",
                    path="/",
                    max_age=31536000,
                )

            if request.headers.get("x-requested-with") == "XMLHttpRequest":
                response.status_code = 204
                del response.headers["location"]
                response.headers["Cache-Control"] = "no-store"

            return response

        if theme not in ("light", "dark", "system"):
            raise HTTPException(422, "invalid_input")

        def persist_theme():
            with factory.begin() as db:
                user, _ = current_user(request, db, settings)

                if user:
                    user.profile.theme = theme

        await run_in_threadpool(persist_theme)

        destination = str(form.get("next", "/"))
        parsed = urlsplit(destination)

        if (
            parsed.scheme
            or parsed.netloc
            or not destination.startswith("/")
            or destination.startswith("//")
            or "\\" in destination
        ):
            destination = "/"

        response = RedirectResponse(
            destination,
            status_code=303,
        )

        response.set_cookie(
            "devhub_theme",
            theme,
            secure=settings.app_env == "production",
            httponly=True,
            samesite="lax",
            max_age=31536000,
        )

        if request.headers.get("x-requested-with") == "XMLHttpRequest":
            response.status_code = 204
            del response.headers["location"]
            response.headers["Cache-Control"] = "no-store"

            return response

        return response

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    @app.get("/readyz")
    def ready(request: Request):
        try:
            check_database(request.app.state.engine)

        except Exception:
            return JSONResponse(
                {"status": "unavailable"},
                status_code=503,
            )

        return {"status": "ready"}

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon():
        file_path = const.TEMPLATES_CONTEXT["fav_vro"]

        if file_path and os.path.isfile(file_path):
            return FileResponse(
                file_path,
                media_type="image/x-icon",
                headers={
                    "Cache-Control": "public, max-age=86400",
                },
            )

        return PlainTextResponse(
            "Not Found",
            status_code=404,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/favicon.svg", include_in_schema=False)
    async def favicon_svg():
        file_path = const.TEMPLATES_CONTEXT["svg_vro"]

        if file_path and os.path.isfile(file_path):
            return FileResponse(
                file_path,
                media_type="image/svg+xml",
                headers={
                    "Cache-Control": "public, max-age=86400",
                },
            )

        return PlainTextResponse(
            "Not Found",
            status_code=404,
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/robots.txt", include_in_schema=False)
    async def devhub_robots_txt(request: Request):
        file_path = const.DHK_TXT

        if file_path and os.path.isfile(file_path):
            return FileResponse(
                file_path,
                media_type="text/plain; charset=utf-8",
            )

        raise HTTPException(status_code=404)

    def content_sitemap_paths() -> list[str]:
        with factory() as db:
            paths = ["/developers", "/projects"]
            paths += [f"/developers/{username}" for username in db.scalars(select(User.username).join(DeveloperProfile, DeveloperProfile.user_id == User.id).where(User.status == "active", DeveloperProfile.visibility == "public")).all()]
            paths += [f"/projects/{username}/{slug}" for username, slug in db.execute(select(User.username, Project.slug).join(Project, Project.owner_id == User.id).where(User.status == "active", Project.visibility == "public")).all()]
            paths += [f"/categories/{slug}" for slug in db.scalars(select(Category.slug).where(Category.active.is_(True))).all()]
            paths += [f"/technologies/{slug}" for slug in db.scalars(select(Technology.slug).where(Technology.active.is_(True))).all()]
        return paths

    @app.get("/sitemap-content.xml", include_in_schema=False)
    def devhub_content_sitemap_xml():
        namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
        ElementTree.register_namespace("", namespace)
        prefix = f"{{{namespace}}}"
        root = ElementTree.Element(f"{prefix}urlset")
        for path in content_sitemap_paths():
            ElementTree.SubElement(ElementTree.SubElement(root, f"{prefix}url"), f"{prefix}loc").text = settings.base_url.rstrip("/") + path
        return Response(ElementTree.tostring(root, encoding="utf-8", xml_declaration=True), media_type="application/xml", headers={"Cache-Control": "no-store"})

    @app.get("/sitemap.xml", include_in_schema=False)
    def devhub_sitemap_xml(request: Request):
        file_path = const.DHK_XML
        namespace = "http://www.sitemaps.org/schemas/sitemap/0.9"
        ElementTree.register_namespace("", namespace)
        prefix = f"{{{namespace}}}"
        if file_path and os.path.isfile(file_path):
            root = ElementTree.parse(file_path).getroot()
            if root.tag in {f"{prefix}sitemapindex", "sitemapindex"}:
                if root.tag == "sitemapindex":
                    prefix = ""
                content_url = settings.base_url.rstrip("/") + "/sitemap-content.xml"
                existing_sitemaps = {entry.text for entry in root.findall(f"{prefix}sitemap/{prefix}loc")}
                if content_url not in existing_sitemaps:
                    ElementTree.SubElement(ElementTree.SubElement(root, f"{prefix}sitemap"), f"{prefix}loc").text = content_url
                return Response(ElementTree.tostring(root, encoding="utf-8", xml_declaration=True), media_type="application/xml", headers={"Cache-Control": "no-store"})
            if root.tag not in {f"{prefix}urlset", "urlset"}:
                return FileResponse(file_path, media_type="application/xml")
            if root.tag == "urlset":
                prefix = ""
        else:
            root = ElementTree.Element(f"{prefix}urlset")
        for entry in list(root.findall(f"{prefix}url")):
            location = entry.findtext(f"{prefix}loc", default="")
            if location.startswith(tuple(settings.base_url.rstrip("/") + prefix for prefix in ("/projects/", "/developers/", "/categories/", "/technologies/"))):
                root.remove(entry)
        existing = {entry.text for entry in root.findall(f"{prefix}url/{prefix}loc")}
        for path in content_sitemap_paths():
            url = settings.base_url.rstrip("/") + path
            if url not in existing:
                ElementTree.SubElement(ElementTree.SubElement(root, f"{prefix}url"), f"{prefix}loc").text = url
        return Response(ElementTree.tostring(root, encoding="utf-8", xml_declaration=True), media_type="application/xml", headers={"Cache-Control": "no-store"})

    @app.exception_handler(HTTPException)
    async def custom_http_error_handler(
        request: Request,
        exc: HTTPException,
    ):
        accepts_html = (
            "text/html"
            in request.headers.get("accept", "").lower()
        )

        if not accepts_html:
            return JSONResponse(
                {"detail": exc.detail},
                status_code=exc.status_code,
                headers={"Cache-Control": "no-store"},
            )

        path = request.url.path
        kind = "home"

        if path in (
            "/login",
            "/register",
            "/forgot-password",
            "/reset-password",
            "/verify-email",
            "/verify-new-email",
        ):
            kind = path.strip("/").replace("-", "_")

        elif path.startswith("/settings"):
            kind = "profile"

        elif path.startswith("/admin"):
            kind = "admin"

        retry_url = {
            "/login": "/login",
            "/register": "/register",
            "/forgot-password": "/forgot-password",
            "/settings": "/settings",
        }.get(path)

        with factory() as db:
            response = render(
                templates,
                request,
                settings,
                db,
                "page.html",
                {
                    "kind": kind,
                    "error": str(exc.detail),
                    "retry_url": retry_url,
                },
                exc.status_code,
            )

        response.headers["Cache-Control"] = "no-store"

        return response

    @app.exception_handler(404)
    async def custom_404_handler(request: Request, _exc):
        client_ip = getattr(
            request.state,
            "client_ip",
            "unknown",
        )

        path = request.url.path

        logger.info(
            "404 from %s path=%r",
            client_ip,
            path[:1024],
        )

        if (
            is_restricted_resource(path)
            or path == "/static"
            or path.startswith("/static/")
            or path == "/api"
            or path.startswith("/api/")
            or path == "/media"
            or path.startswith("/media/")
            or path in {"/developers", "/projects", "/categories", "/technologies"}
            or path.startswith(("/developers/", "/projects/", "/categories/", "/technologies/"))
            or path.startswith(("/mailer", "/scan"))
        ):
            return PlainTextResponse(
                "Not Found",
                status_code=404,
                headers={"Cache-Control": "no-store"},
            )

        return RedirectResponse(
            url=const.E44_URL,
            status_code=303,
        )

    @app.exception_handler(Exception)
    async def custom_500_handler(request: Request, exc: Exception):
        logger.exception(
            "Unhandled application error: %s path=%s",
            type(exc).__name__,
            request.url.path,
        )

        accepts = request.headers.get("accept", "").lower()
        if "text/html" in accepts:
            locale = request.cookies.get("devhub_locale", "en")
            if locale not in LANGUAGES:
                locale = "en"
            words = CATALOG.get(locale, CATALOG["en"])
            title = html_lib.escape(str(words.get("error", "Error")))
            message = html_lib.escape(str(words.get("request_failed", "Request failed")))
            retry = html_lib.escape(str(words.get("retry", "Try again")))
            app_name = html_lib.escape(settings.app_name)
            body = (
                '<!doctype html><html lang="' + html_lib.escape(locale) + '"><head>'
                '<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                f"<title>{title} · {app_name}</title><link rel=\"stylesheet\" href=\"/static/css/app.css\"></head>"
                f'<body><main class="container"><section class="panel"><h1>{title}</h1>'
                f'<p role="alert">{message}</p><a class="button button-secondary" href="/">{retry}</a>'
                "</section></main></body></html>"
            )
            response = HTMLResponse(body, status_code=500, headers={"Cache-Control": "no-store"})
        elif "application/json" in accepts:
            response = JSONResponse({"detail": "Internal Server Error"}, status_code=500, headers={"Cache-Control": "no-store"})
        else:
            response = PlainTextResponse("Internal Server Error", status_code=500, headers={"Cache-Control": "no-store"})

        apply_security_headers(
            response.headers,
            request.scope.get("path", ""),
            settings,
            request.scope.get("scheme", "http"),
        )

        return response

    return app


app = create_app()
