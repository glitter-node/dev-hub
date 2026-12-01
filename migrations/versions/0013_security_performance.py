from alembic import op
import sqlalchemy as sa

revision = "0013_security_performance"
down_revision = "0012_administration_moderation"
branch_labels = None
depends_on = None

INDEXES = (
    ("rate_limits", "ix_rate_limits_window_key", ("window_start", "key_hash")),
    ("email_verification_tokens", "ix_email_verify_expiry", ("expires_at", "id")),
    ("password_reset_tokens", "ix_password_reset_expiry", ("expires_at", "id")),
    ("email_change_tokens", "ix_email_change_expiry", ("expires_at", "id")),
    ("user_sessions", "ix_sessions_user_active", ("user_id", "revoked_at", "expires_at")),
    ("notifications", "ix_notifications_recipient_id", ("recipient_id", "id")),
    ("content_reports", "ix_reports_reporter_id", ("reporter_id", "id")),
    ("projects", "ix_projects_public_moderation_date", ("visibility", "moderation_restricted", "published_at", "id")),
    ("developer_profiles", "ix_developers_public_moderation_date", ("visibility", "moderation_restricted", "updated_at", "user_id")),
)


def upgrade():
    connection = op.get_bind()
    for table, name, fields in INDEXES:
        existing = {item["name"]: item for item in sa.inspect(connection).get_indexes(table)}
        if name not in existing:
            op.create_index(name, table, list(fields))
        elif tuple(existing[name]["column_names"]) != fields or existing[name].get("unique"):
            raise RuntimeError("Existing security performance index definition differs")


def downgrade():
    connection = op.get_bind()
    for table, name, _ in reversed(INDEXES):
        if name in {item["name"] for item in sa.inspect(connection).get_indexes(table)}:
            op.drop_index(name, table_name=table)
