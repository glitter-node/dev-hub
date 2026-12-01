from alembic import op
import sqlalchemy as sa

revision = "0012_administration_moderation"
down_revision = "0011_collaboration_finalize"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    def columns(table):
        return {column["name"] for column in sa.inspect(connection).get_columns(table)}
    for table in ("developer_profiles", "projects", "organizations"):
        if "moderation_restricted" not in columns(table):
            op.add_column(table, sa.Column("moderation_restricted", sa.Boolean(), nullable=False, server_default=sa.text("0")))
    for table in ("project_discussions", "discussion_replies", "project_comments", "release_comments"):
        for name in ("moderation_hidden", "moderation_previous_hidden"):
            if name not in columns(table):
                op.add_column(table, sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.text("0")))
    for name, column in (
        ("target_author_id", sa.Column("target_author_id", sa.BigInteger(), nullable=True)),
        ("reviewer_id", sa.Column("reviewer_id", sa.BigInteger(), nullable=True)),
        ("evidence", sa.Column("evidence", sa.Text(), nullable=True)),
        ("reviewed_at", sa.Column("reviewed_at", sa.DateTime(), nullable=True)),
    ):
        if name not in columns("content_reports"):
            op.add_column("content_reports", column)
    existing_fks = sa.inspect(connection).get_foreign_keys("content_reports")
    for column, name in (("target_author_id", "fk_report_target_author"), ("reviewer_id", "fk_report_reviewer")):
        if not any(row.get("constrained_columns") == [column] and row.get("referred_table") == "users" for row in existing_fks):
            op.create_foreign_key(name, "content_reports", "users", [column], ["id"])
    checks = {row["name"]: str(row.get("sqltext") or "") for row in sa.inspect(connection).get_check_constraints("content_reports")}
    if "ck_content_reports_target" in checks and "organization" not in checks["ck_content_reports_target"]:
        op.execute("ALTER TABLE content_reports DROP CONSTRAINT ck_content_reports_target")
    if "ck_content_reports_target" not in {row["name"] for row in sa.inspect(connection).get_check_constraints("content_reports")}:
        op.create_check_constraint("ck_content_reports_target", "content_reports", "target_type IN ('discussion', 'discussion_reply', 'project_comment', 'release_comment', 'message', 'project', 'developer', 'organization', 'release')")
    if "moderation_actions" not in sa.inspect(connection).get_table_names():
        op.create_table("moderation_actions",
            sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
            sa.Column("actor_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("subject_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("report_id", sa.BigInteger(), sa.ForeignKey("content_reports.id"), nullable=True),
            sa.Column("target_type", sa.String(30), nullable=False),
            sa.Column("target_id", sa.BigInteger(), nullable=False),
            sa.Column("action", sa.String(30), nullable=False),
            sa.Column("reason", sa.String(500), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=False))
    indexes = {row["name"] for row in sa.inspect(connection).get_indexes("moderation_actions")}
    for name, fields in (("ix_moderation_actions_subject", ["subject_id", "id"]), ("ix_moderation_actions_report", ["report_id", "id"])):
        if name not in indexes:
            op.create_index(name, "moderation_actions", fields)
    if "moderation_policy" not in sa.inspect(connection).get_table_names():
        op.create_table("moderation_policy",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
            sa.Column("intake_enabled", sa.Boolean(), nullable=False, server_default=sa.text("1")),
            sa.Column("reports_per_hour", sa.Integer(), nullable=False, server_default=sa.text("10")),
            sa.Column("updated_by", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.CheckConstraint("id = 1", name="ck_moderation_policy_single"),
            sa.CheckConstraint("reports_per_hour BETWEEN 1 AND 10", name="ck_moderation_policy_limit"))
    connection.execute(sa.text("INSERT INTO moderation_policy (id, intake_enabled, reports_per_hour, updated_at) SELECT 1, 1, 10, UTC_TIMESTAMP() WHERE NOT EXISTS (SELECT 1 FROM moderation_policy WHERE id = 1)"))
    for name in ("moderation.read", "moderation.manage", "moderation.enforce", "moderation.settings"):
        connection.execute(sa.text("INSERT INTO permissions (name) SELECT :name WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE name = :name)"), {"name": name})
        roles = ("administrator", "moderator") if name in ("moderation.read", "moderation.manage") else ("administrator",)
        for role in roles:
            connection.execute(sa.text("INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name = :name WHERE r.name = :role AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id)"), {"name": name, "role": role})


def downgrade():
    raise RuntimeError("Moderation history requires an operator-managed backup and rollback")
