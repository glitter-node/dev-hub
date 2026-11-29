from alembic import op
import sqlalchemy as sa

revision = "0008_communication"
down_revision = "0007_release_management"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing_columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("projects")}
    for column in ("discussions_enabled", "project_comments_enabled", "release_comments_enabled"):
        if column not in existing_columns:
            op.add_column("projects", sa.Column(column, sa.Boolean(), nullable=False, server_default=sa.true()))
    existing_tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "project_discussions" not in existing_tables:
        op.create_table("project_discussions", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False), sa.Column("author_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("category", sa.String(20), nullable=False), sa.Column("title", sa.String(150), nullable=False), sa.Column("body", sa.Text(), nullable=False), sa.Column("pinned", sa.Boolean(), nullable=False), sa.Column("locked", sa.Boolean(), nullable=False), sa.Column("resolved", sa.Boolean(), nullable=False), sa.Column("hidden", sa.Boolean(), nullable=False), sa.Column("deleted_at", sa.DateTime()), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False), sa.Column("last_activity_at", sa.DateTime(), nullable=False))
        op.create_index("ix_project_discussions_project_id", "project_discussions", ["project_id"])
        op.create_index("ix_discussions_project_activity", "project_discussions", ["project_id", "last_activity_at", "id"])
        op.create_index("ix_discussions_project_category_activity", "project_discussions", ["project_id", "category", "last_activity_at", "id"])
    if "discussion_replies" not in existing_tables:
        op.create_table("discussion_replies", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("discussion_id", sa.BigInteger(), sa.ForeignKey("project_discussions.id", ondelete="CASCADE"), nullable=False), sa.Column("author_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("parent_id", sa.BigInteger(), sa.ForeignKey("discussion_replies.id", ondelete="SET NULL")), sa.Column("body", sa.Text(), nullable=False), sa.Column("hidden", sa.Boolean(), nullable=False), sa.Column("deleted_at", sa.DateTime()), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False))
        op.create_index("ix_discussion_replies_thread", "discussion_replies", ["discussion_id", "id"])
    for table, parent in (("project_comments", "projects"), ("release_comments", "releases")):
        if table in existing_tables:
            continue
        parent_column = "project_id" if parent == "projects" else "release_id"
        op.create_table(table, sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column(parent_column, sa.BigInteger(), sa.ForeignKey(f"{parent}.id", ondelete="CASCADE"), nullable=False), sa.Column("author_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("root_id", sa.BigInteger(), sa.ForeignKey(f"{table}.id", ondelete="SET NULL")), sa.Column("reply_to_id", sa.BigInteger(), sa.ForeignKey(f"{table}.id", ondelete="SET NULL")), sa.Column("body", sa.Text(), nullable=False), sa.Column("hidden", sa.Boolean(), nullable=False), sa.Column("deleted_at", sa.DateTime()), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False))
        op.create_index(f"ix_{table}_{parent_column}", table, [parent_column])
        op.create_index(f"ix_{table}_thread", table, [parent_column, "root_id", "id"])
    if "direct_conversations" not in existing_tables:
        op.create_table("direct_conversations", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("lower_user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("higher_user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("last_message_at", sa.DateTime()), sa.UniqueConstraint("lower_user_id", "higher_user_id", name="uq_direct_conversations_pair"), sa.CheckConstraint("lower_user_id < higher_user_id", name="ck_direct_conversations_order"))
        op.create_index("ix_direct_conversations_higher_user_id", "direct_conversations", ["higher_user_id"])
    if "direct_conversation_participants" not in existing_tables:
        op.create_table("direct_conversation_participants", sa.Column("conversation_id", sa.BigInteger(), sa.ForeignKey("direct_conversations.id", ondelete="CASCADE"), primary_key=True), sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True), sa.Column("last_read_message_id", sa.BigInteger()), sa.Column("archived", sa.Boolean(), nullable=False))
        op.create_index("ix_direct_participants_user", "direct_conversation_participants", ["user_id", "archived", "conversation_id"])
    if "direct_messages" not in existing_tables:
        op.create_table("direct_messages", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("conversation_id", sa.BigInteger(), sa.ForeignKey("direct_conversations.id", ondelete="CASCADE"), nullable=False), sa.Column("sender_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("body", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False))
        op.create_index("ix_direct_messages_conversation", "direct_messages", ["conversation_id", "id"])
    if "notifications" not in existing_tables:
        op.create_table("notifications", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("recipient_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("actor_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("event_key", sa.String(120), nullable=False), sa.Column("kind", sa.String(40), nullable=False), sa.Column("target_id", sa.BigInteger(), nullable=False), sa.Column("read_at", sa.DateTime()), sa.Column("created_at", sa.DateTime(), nullable=False), sa.UniqueConstraint("recipient_id", "event_key", name="uq_notifications_event"))
        op.create_index("ix_notifications_recipient_read", "notifications", ["recipient_id", "read_at", "id"])
    if "communication_preferences" not in existing_tables:
        op.create_table("communication_preferences", sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True), sa.Column("message_policy", sa.String(20), nullable=False), sa.Column("notification_flags", sa.Integer(), nullable=False), sa.CheckConstraint("message_policy IN ('following', 'everyone', 'nobody')", name="ck_communication_message_policy"))
    if "release_notification_jobs" not in existing_tables:
        op.create_table("release_notification_jobs", sa.Column("release_id", sa.BigInteger(), sa.ForeignKey("releases.id", ondelete="CASCADE"), primary_key=True), sa.Column("last_follow_id", sa.BigInteger(), nullable=False), sa.Column("max_follow_id", sa.BigInteger(), nullable=False), sa.Column("completed", sa.Boolean(), nullable=False))
        op.create_index("ix_release_notification_jobs_pending", "release_notification_jobs", ["completed", "release_id"])
    if "user_blocks" not in existing_tables:
        op.create_table("user_blocks", sa.Column("blocker_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True), sa.Column("blocked_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True), sa.Column("created_at", sa.DateTime(), nullable=False), sa.CheckConstraint("blocker_id <> blocked_id", name="ck_user_blocks_not_self"))
        op.create_index("ix_user_blocks_blocked", "user_blocks", ["blocked_id", "blocker_id"])
    if "content_reports" not in existing_tables:
        op.create_table("content_reports", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("reporter_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("target_type", sa.String(30), nullable=False), sa.Column("target_id", sa.BigInteger(), nullable=False), sa.Column("reason", sa.String(30), nullable=False), sa.Column("description", sa.String(2000), nullable=False), sa.Column("message_evidence", sa.Text()), sa.Column("status", sa.String(20), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.UniqueConstraint("reporter_id", "target_type", "target_id", name="uq_content_reports_once"), sa.CheckConstraint("target_type IN ('discussion', 'discussion_reply', 'project_comment', 'release_comment', 'message')", name="ck_content_reports_target"), sa.CheckConstraint("reason IN ('spam', 'harassment', 'abuse', 'inappropriate', 'privacy', 'other')", name="ck_content_reports_reason"))
        op.create_index("ix_content_reports_status", "content_reports", ["status", "created_at", "id"])


def downgrade() -> None:
    for table in ("content_reports", "user_blocks", "communication_preferences", "release_notification_jobs", "notifications", "direct_messages", "direct_conversation_participants", "direct_conversations", "release_comments", "project_comments", "discussion_replies", "project_discussions"):
        if sa.inspect(op.get_bind()).has_table(table):
            op.drop_table(table)
    for column in ("release_comments_enabled", "project_comments_enabled", "discussions_enabled"):
        if any(item["name"] == column for item in sa.inspect(op.get_bind()).get_columns("projects")):
            op.drop_column("projects", column)
