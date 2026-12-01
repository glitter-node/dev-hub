from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.core.web import current_user, permission_names, render


def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    @router.get("/admin/security")
    def security_status(request: Request):
        with factory() as db:
            user, _ = current_user(request, db, settings)
            if not user:
                return RedirectResponse("/login", 303)
            permissions = permission_names(db, user.id)
            if not {"admin.access", "audit.read"}.issubset(permissions):
                raise HTTPException(403, "forbidden")
            pool = request.app.state.engine.pool
            metrics = request.app.state.request_metrics.snapshot() if settings.security_metrics_enabled else None
            policy = {
                "security_ops_csp": settings.csp_enabled and settings.security_headers_enabled,
                "security_ops_app_hsts": settings.hsts_enabled,
                "security_ops_metrics": settings.security_metrics_enabled,
                "security_ops_body_bytes": settings.request_body_max_bytes,
                "security_ops_session_seconds": settings.session_ttl_seconds,
                "security_ops_activity_seconds": settings.session_activity_interval_seconds,
                "security_ops_pool_limit": settings.db_pool_size + settings.db_max_overflow,
                "security_ops_pool_checked_out": pool.checkedout(),
                "security_ops_pool_timeout": settings.db_pool_timeout,
            }
            return render(templates, request, settings, db, "security_operations.html", {"admin_section": "security", "admin_permissions": {name: True for name in permissions}, "security_policy": policy, "metrics": metrics})

    return router
