import base64
import hashlib
from html.parser import HTMLParser

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send


MAIN_CSP = "; ".join((
    "default-src 'none'",
    "base-uri 'none'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    "frame-src 'none'",
    "child-src 'none'",
    "form-action 'self'",
    "script-src 'self'",
    "script-src-elem 'self'",
    "script-src-attr 'none'",
    "style-src 'self'",
    "style-src-elem 'self'",
    "style-src-attr 'none'",
    "img-src 'self'",
    "font-src 'self'",
    "connect-src 'self'",
    "media-src 'none'",
    "worker-src 'none'",
    "manifest-src 'self'",
))

SVG_CSP = "; ".join((
    "default-src 'none'",
    "base-uri 'none'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    "frame-src 'none'",
    "child-src 'none'",
    "form-action 'none'",
    "script-src 'none'",
    "script-src-elem 'none'",
    "script-src-attr 'none'",
    "style-src 'none'",
    "style-src-elem 'none'",
    "style-src-attr 'none'",
    "img-src data:",
    "font-src 'none'",
    "connect-src 'none'",
    "media-src 'none'",
    "worker-src 'none'",
    "manifest-src 'none'",
))

COMMON_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
}

SENSITIVE_PATHS = (
    "/login",
    "/register",
    "/verify-email",
    "/resend-verification",
    "/forgot-password",
    "/reset-password",
    "/verify-new-email",
    "/dashboard",
    "/settings",
    "/admin",
    "/messages",
    "/notifications",
    "/communication",
    "/collaboration",
    "/media/",
    "/release-assets/",
)

SAME_ORIGIN_PATHS = (
    "/login",
    "/register",
    "/logout",
    "/resend-verification",
    "/forgot-password",
    "/dashboard",
    "/settings",
    "/admin",
    "/locale",
    "/theme",
)

TOKEN_PATHS = (
    "/verify-email",
    "/reset-password",
    "/verify-new-email",
)

DOCS_PATHS = frozenset((
    "/docs",
    "/redoc",
))

SVG_PATHS = frozenset((
    "/favicon.svg",
    "/static/gimg/favicon/favicon.svg",
    "/static/gimg/favicon/glitter_circle-512.svg",
))


class InlineScriptParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts = []
        self.active = False
        self.fragments = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            attributes = dict(attrs)
            script_type = (attributes.get("type") or "").lower()
            self.active = (
                "src" not in attributes
                and script_type in ("", "text/javascript", "module")
            )
            self.fragments = []

    def handle_data(self, data):
        if self.active:
            self.fragments.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self.active:
            script = "".join(self.fragments)

            if script.strip():
                self.scripts.append(script)

            self.active = False
            self.fragments = []


def docs_csp(html: str) -> str:
    parser = InlineScriptParser()
    parser.feed(html.replace("\r\n", "\n").replace("\r", "\n"))
    parser.close()

    hashes = dict.fromkeys(
        "'sha256-"
        + base64.b64encode(
            hashlib.sha256(script.encode("utf-8")).digest()
        ).decode("ascii")
        + "'"
        for script in parser.scripts
    )

    script_sources = " ".join((
        "'self'",
        "https://cdn.jsdelivr.net",
        *hashes,
    ))

    return "; ".join((
        "default-src 'none'",
        "base-uri 'none'",
        "object-src 'none'",
        "frame-ancestors 'none'",
        "frame-src 'none'",
        "child-src 'none'",
        "form-action 'self'",
        "script-src " + script_sources,
        "script-src-elem " + script_sources,
        "script-src-attr 'none'",
        "style-src 'self' https://cdn.jsdelivr.net",
        "style-src-elem 'self' https://cdn.jsdelivr.net",
        "style-src-attr 'none'",
        "img-src 'self'",
        "font-src 'self'",
        "connect-src 'self'",
        "media-src 'none'",
        "worker-src 'none'",
        "manifest-src 'none'",
    ))


DOCS_CSP = docs_csp("")


def get_content_type(headers: MutableHeaders) -> str:
    return (
        headers.get("content-type", "")
        .split(";", 1)[0]
        .strip()
        .lower()
    )


def is_svg_resource(
    path: str,
    headers: MutableHeaders,
) -> bool:
    return (
        path in SVG_PATHS
        and get_content_type(headers) == "image/svg+xml"
    )


def resolve_csp(
    headers: MutableHeaders,
    path: str,
    scheme: str = "http",
    docs_policy: str | None = None,
) -> str:
    if is_svg_resource(path, headers):
        policy = SVG_CSP

    elif (
        path in DOCS_PATHS
        and docs_policy
        and get_content_type(headers) == "text/html"
    ):
        policy = docs_policy

    else:
        policy = MAIN_CSP

    if scheme == "https":
        policy += "; upgrade-insecure-requests"

    return policy


def apply_security_headers(
    headers: MutableHeaders,
    path: str,
    settings,
    scheme: str = "http",
    docs_policy: str | None = None,
) -> None:
    if settings.security_headers_enabled:
        for name, value in COMMON_SECURITY_HEADERS.items():
            headers[name] = value

        if path.startswith(TOKEN_PATHS):
            headers["Referrer-Policy"] = "no-referrer"
            headers["Cache-Control"] = "no-store"
            headers["X-Robots-Tag"] = "noindex, nofollow"

        elif path.startswith(SAME_ORIGIN_PATHS):
            headers["Referrer-Policy"] = "same-origin"
            headers["Cache-Control"] = "no-store"
            headers["X-Robots-Tag"] = "noindex, nofollow"

        elif path.startswith(SENSITIVE_PATHS):
            if "no-store" not in headers.get("Cache-Control", ""):
                headers["Cache-Control"] = "no-store"
            headers["X-Robots-Tag"] = "noindex, nofollow"

        elif path in DOCS_PATHS or path == "/openapi.json":
            headers["Cache-Control"] = "no-store"

    if settings.security_headers_enabled and settings.csp_enabled:
        headers["Content-Security-Policy"] = resolve_csp(
            headers,
            path,
            scheme,
            docs_policy,
        )

    elif "Content-Security-Policy" in headers:
        del headers["Content-Security-Policy"]

    if "Content-Security-Policy-Report-Only" in headers:
        del headers["Content-Security-Policy-Report-Only"]

    if (
        settings.hsts_enabled
        and scheme == "https"
        and headers.get("strict-transport-security") is None
    ):
        headers["Strict-Transport-Security"] = (
            f"max-age={settings.hsts_max_age}"
            + (
                "; includeSubDomains"
                if settings.hsts_include_subdomains
                else ""
            )
            + (
                "; preload"
                if settings.hsts_preload
                else ""
            )
        )


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                content_type = get_content_type(headers)

                docs_policy = (
                    scope.get("state", {}).get("docs_csp")
                    if message["status"] == 200
                    and content_type == "text/html"
                    else None
                )

                apply_security_headers(
                    headers,
                    scope["path"],
                    self.settings,
                    scope.get("scheme", "http"),
                    docs_policy,
                )

            await send(message)

        await self.app(scope, receive, send_with_headers)
