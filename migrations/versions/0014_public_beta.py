from alembic import op
import sqlalchemy as sa

revision = "0014_public_beta"
down_revision = "0013_security_performance"
branch_labels = None
depends_on = None


def upgrade():
    if "beta_onboarding" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table("beta_onboarding", sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True), sa.Column("dismissed", sa.Boolean(), nullable=False, server_default="0"))
    if "beta_policy_acceptances" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table("beta_policy_acceptances", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("terms_version", sa.String(40), nullable=False), sa.Column("privacy_version", sa.String(40), nullable=False), sa.Column("fingerprint", sa.String(64), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False))
    if "ix_beta_acceptances_user_id" not in {item["name"] for item in sa.inspect(op.get_bind()).get_indexes("beta_policy_acceptances")}:
        op.create_index("ix_beta_acceptances_user_id", "beta_policy_acceptances", ["user_id", "id"])
    if "beta_feedback" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table("beta_feedback", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("category", sa.String(20), nullable=False), sa.Column("title", sa.String(150), nullable=False), sa.Column("body", sa.Text(), nullable=False), sa.Column("status", sa.String(20), nullable=False, server_default="open"), sa.Column("response", sa.Text(), nullable=False), sa.Column("revision", sa.Integer(), nullable=False, server_default="1"), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False), sa.CheckConstraint("status IN ('open', 'in_review', 'resolved', 'closed', 'withdrawn')", name="ck_beta_feedback_status"), sa.CheckConstraint("category IN ('bug', 'idea', 'accessibility', 'other')", name="ck_beta_feedback_category"))
    if "ix_beta_feedback_user_id" not in {item["name"] for item in sa.inspect(op.get_bind()).get_indexes("beta_feedback")}:
        op.create_index("ix_beta_feedback_user_id", "beta_feedback", ["user_id", "id"])
    if "ix_beta_feedback_status_id" not in {item["name"] for item in sa.inspect(op.get_bind()).get_indexes("beta_feedback")}:
        op.create_index("ix_beta_feedback_status_id", "beta_feedback", ["status", "id"])

    connection = op.get_bind()
    for name in ("beta.feedback.read", "beta.feedback.manage"):
        connection.execute(sa.text("INSERT INTO permissions (name) SELECT :name WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE name = :name)"), {"name": name})
        connection.execute(sa.text("INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name = :name WHERE r.name = :role AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id)"), {"name": name, "role": "administrator"})


def downgrade():
    raise RuntimeError("Beta feedback and policy history require an operator-managed backup and rollback")
