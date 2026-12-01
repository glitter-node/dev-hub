import re

from starlette.formparsers import MultiPartException
from starlette.responses import PlainTextResponse


PROJECT_MEDIA = re.compile(r"/dashboard/projects/[0-9]+/(cover|images)/?\Z")
RELEASE_UPLOAD = re.compile(r"/dashboard/projects/[0-9]+/releases/[0-9]+/assets/upload/?\Z")


def body_limit(settings, path):
    base = settings.request_body_max_bytes
    if path.rstrip("/") == "/dashboard/profile/avatar":
        return settings.media_avatar_max_bytes + base
    match = PROJECT_MEDIA.fullmatch(path)
    if match:
        return (settings.media_cover_max_bytes if match[1] == "cover" else settings.media_gallery_max_bytes) + base
    if RELEASE_UPLOAD.fullmatch(path):
        return settings.release_asset_max_bytes + base
    return base


class RequestLimitsMiddleware:
    def __init__(self, app, settings):
        self.app = app
        self.settings = settings

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = scope.get("headers", [])
        if scope.get("method") not in {"GET", "HEAD", "OPTIONS"} and any(key == b"sec-fetch-site" and value.lower() == b"cross-site" for key, value in headers):
            await PlainTextResponse("Cross-site request denied", 403, headers={"Cache-Control": "no-store"})(scope, receive, send)
            return
        sizes = [value for key, value in headers if key == b"content-length"]
        transfer = [value for key, value in headers if key == b"transfer-encoding"]
        limit = body_limit(self.settings, scope["path"])
        if len(sizes) > 1 or len(transfer) > 1 or (transfer and transfer[0].lower() != b"chunked") or (sizes and transfer) or (sizes and (len(sizes[0]) > 20 or not sizes[0].isdigit())):
            await PlainTextResponse("Invalid request framing", 400, headers={"Cache-Control": "no-store"})(scope, receive, send)
            return
        if sizes and int(sizes[0]) > limit:
            await PlainTextResponse("Request body too large", 413, headers={"Cache-Control": "no-store"})(scope, receive, send)
            return
        count = 0
        exceeded = False
        started = False
        sent_limit = False

        async def bounded_receive():
            nonlocal count, exceeded
            message = await receive()
            if message["type"] == "http.request":
                count += len(message.get("body", b""))
                if count > limit:
                    exceeded = True
                    raise MultiPartException("Request body too large")
            return message

        async def bounded_send(message):
            nonlocal started, sent_limit
            if exceeded and not started:
                if not sent_limit:
                    sent_limit = True
                    await PlainTextResponse("Request body too large", 413, headers={"Cache-Control": "no-store"})(scope, receive, send)
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, bounded_receive, bounded_send)
        except Exception:
            if not exceeded or started:
                raise
            if not sent_limit:
                await PlainTextResponse("Request body too large", 413, headers={"Cache-Control": "no-store"})(scope, receive, send)
