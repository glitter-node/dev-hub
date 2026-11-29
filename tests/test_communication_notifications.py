from types import SimpleNamespace

from starlette.routing import Match

from app.core.communication_notifications import notify, notification_visible_filter
from app.core.models import ReleaseNotificationJob
from app.modules.communication_notifications import setup


def test_notification_routes_keep_read_changes_on_post():
    router = setup(None, None, None)

    def match(path, method):
        scope = {"type": "http", "method": method, "path": path}
        return next((route.endpoint.__name__ for route in router.routes if route.matches(scope)[0] == Match.FULL), None)

    assert match("/notifications", "GET") == "listing"
    assert match("/notifications/4/read", "POST") == "read"
    assert match("/notifications/read-all", "POST") == "read_all"
    assert match("/notifications/4/read", "GET") is None
    assert match("/communication/unread", "GET") == "counts"


def test_self_notification_is_suppressed_without_database_access():
    notify(None, SimpleNamespace(communication_enabled=True, notifications_enabled=True), 4, 4, "message", 7)


def test_disabled_notification_is_suppressed_without_database_access():
    notify(None, SimpleNamespace(communication_enabled=False, notifications_enabled=True), 4, 5, "message", 7)


def test_unread_visibility_is_checked_for_each_resource_type():
    expression = str(notification_visible_filter(4))
    for table in ("project_comments", "release_comments", "project_discussions", "discussion_replies", "direct_messages", "developer_follows", "releases", "user_blocks"):
        assert table in expression


def test_release_notification_job_has_persistent_cursor():
    assert {"release_id", "last_follow_id", "max_follow_id", "completed"}.issubset(ReleaseNotificationJob.__table__.columns.keys())
