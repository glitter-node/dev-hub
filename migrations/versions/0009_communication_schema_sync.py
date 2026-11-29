from alembic import op
import sqlalchemy as sa


revision = "0009_communication_schema_sync"
down_revision = "0008_communication"
branch_labels = None
depends_on = None


def _inspector():
    return sa.inspect(op.get_bind())


def _columns(table):
    return {item["name"] for item in _inspector().get_columns(table)}


def _tables():
    return set(_inspector().get_table_names())


def _indexes(table):
    return {item["name"] for item in _inspector().get_indexes(table)}


def _unique_constraints(table):
    return {item["name"] for item in _inspector().get_unique_constraints(table) if item.get("name")}


def _check_constraints(table):
    return {item["name"] for item in _inspector().get_check_constraints(table) if item.get("name")}


def _add_column(table, column):
    if column.name not in _columns(table):
        op.add_column(table, column)


def _add_index(name, table, columns):
    if name not in _indexes(table):
        op.create_index(name, table, columns)


def _add_unique(name, table, columns):
    if name not in _unique_constraints(table):
        op.create_unique_constraint(name, table, columns)


def _add_check(name, table, condition):
    if name not in _check_constraints(table):
        op.create_check_constraint(name, table, condition)


def _create_release_notification_jobs():
    op.create_table(
        "release_notification_jobs",
        sa.Column("release_id", sa.BigInteger(), sa.ForeignKey("releases.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("last_follow_id", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("max_follow_id", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_release_notification_jobs_pending", "release_notification_jobs", ["completed", "release_id"])


def upgrade() -> None:
    tables = _tables()

    if "projects" in tables:
        for name in ("discussions_enabled", "project_comments_enabled", "release_comments_enabled"):
            _add_column("projects", sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.true()))

    for table in ("project_discussions", "discussion_replies", "project_comments", "release_comments"):
        if table in tables:
            _add_column(table, sa.Column("hidden", sa.Boolean(), nullable=False, server_default=sa.false()))

    if "project_discussions" in tables:
        _add_index("ix_discussions_project_category_activity", "project_discussions", ["project_id", "category", "last_activity_at", "id"])

    if "release_notification_jobs" not in tables:
        _create_release_notification_jobs()
    else:
        _add_column("release_notification_jobs", sa.Column("last_follow_id", sa.BigInteger(), nullable=False, server_default="0"))
        _add_column("release_notification_jobs", sa.Column("max_follow_id", sa.BigInteger(), nullable=False, server_default="0"))
        _add_column("release_notification_jobs", sa.Column("completed", sa.Boolean(), nullable=False, server_default=sa.false()))
        _add_index("ix_release_notification_jobs_pending", "release_notification_jobs", ["completed", "release_id"])
        op.execute(
            sa.text(
                "UPDATE release_notification_jobs j "
                "JOIN releases r ON r.id = j.release_id "
                "JOIN projects p ON p.id = r.project_id "
                "SET j.max_follow_id = COALESCE((SELECT MAX(f.id) FROM developer_follows f WHERE f.following_id = p.owner_id), 0) "
                "WHERE j.max_follow_id = 0"
            )
        )

    if "communication_preferences" in tables:
        _add_check("ck_communication_message_policy", "communication_preferences", "message_policy IN ('following', 'everyone', 'nobody')")

    if "user_blocks" in tables:
        _add_check("ck_user_blocks_not_self", "user_blocks", "blocker_id <> blocked_id")
        _add_index("ix_user_blocks_blocked", "user_blocks", ["blocked_id", "blocker_id"])

    if "content_reports" in tables:
        _add_unique("uq_content_reports_once", "content_reports", ["reporter_id", "target_type", "target_id"])
        _add_check("ck_content_reports_target", "content_reports", "target_type IN ('discussion', 'discussion_reply', 'project_comment', 'release_comment', 'message')")
        _add_check("ck_content_reports_reason", "content_reports", "reason IN ('spam', 'harassment', 'abuse', 'inappropriate', 'privacy', 'other')")
        _add_index("ix_content_reports_status", "content_reports", ["status", "created_at", "id"])


def downgrade() -> None:
    raise RuntimeError("0009_communication_schema_sync is a forward-only repair; restore a database backup to recover the pre-sync schema")
