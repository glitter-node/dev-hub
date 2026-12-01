from collections import Counter
from threading import Lock
from time import monotonic


class RequestMetrics:
    def __init__(self):
        self.lock = Lock()
        self.started = monotonic()
        self.active = 0
        self.total = 0
        self.statuses = Counter()
        self.latency = Counter()

    def enter(self):
        with self.lock:
            self.active += 1

    def leave(self, status, elapsed):
        bucket = next((str(value) for value in (50, 100, 250, 500, 1000, 5000) if elapsed <= value), "over")
        with self.lock:
            self.active -= 1
            self.total += 1
            self.statuses[f"{status // 100}xx" if 100 <= status <= 599 else "incomplete"] += 1
            self.latency[bucket] += 1

    def snapshot(self):
        with self.lock:
            return {"uptime": int(monotonic() - self.started), "active": self.active, "total": self.total,
                    "statuses": dict(self.statuses), "latency": {key: self.latency[key] for key in ("50", "100", "250", "500", "1000", "5000", "over")}}


class MetricsMiddleware:
    def __init__(self, app, metrics):
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        start = monotonic()
        status = 0
        self.metrics.enter()

        async def observe(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, observe)
        except Exception:
            if not status:
                status = 500
            raise
        finally:
            self.metrics.leave(status, (monotonic() - start) * 1000)
