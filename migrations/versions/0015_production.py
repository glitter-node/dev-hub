from alembic import op
import sqlalchemy as sa

revision = "0015_production"
down_revision = "0014_public_beta"
branch_labels = None
depends_on = None


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("privacy_requests"):
        op.create_table(
            "privacy_requests",
            sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
            sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("kind", sa.String(20), nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("response", sa.Text(), nullable=False),
            sa.Column("status", sa.String(20), nullable=False, server_default="open"),
            sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.Column("updated_at", sa.DateTime(), nullable=False),
            sa.Column("text_cleared_at", sa.DateTime(), nullable=True),
            sa.CheckConstraint("kind IN ('access', 'correction', 'deletion', 'other')", name="ck_privacy_request_kind"),
            sa.CheckConstraint("status IN ('open', 'in_review', 'closed', 'withdrawn')", name="ck_privacy_request_status"),
        )
    indexes = {row["name"] for row in sa.inspect(op.get_bind()).get_indexes("privacy_requests")}
    for name, columns in (("ix_privacy_requests_user_id", ["user_id", "id"]), ("ix_privacy_requests_status_id", ["status", "id"]), ("ix_privacy_requests_retention", ["status", "updated_at"])):
        if name not in indexes:
            op.create_index(name, "privacy_requests", columns)
    connection = op.get_bind()
    for name in ("privacy.requests.read", "privacy.requests.manage"):
        connection.execute(sa.text("INSERT INTO permissions (name) SELECT :name WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE name = :name)"), {"name": name})
        connection.execute(sa.text("INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name = :name WHERE r.name = 'administrator' AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id)"), {"name": name})


def downgrade():
    raise RuntimeError("Privacy requests require an operator-managed backup and rollback")
