from alembic import op
import sqlalchemy as sa

revision = "0011_collaboration_finalize"
down_revision = "0010_collaboration"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("projects", sa.Column("personal_owner_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("fk_project_personal_owner", "projects", "users", ["personal_owner_id"], ["id"])
    op.create_index("ix_projects_personal_owner_id", "projects", ["personal_owner_id"])
    op.add_column("organization_projects", sa.Column("owned", sa.Boolean(), nullable=False, server_default=sa.text("0")))
    op.add_column("organization_invites", sa.Column("inviter_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("fk_org_invite_inviter", "organization_invites", "users", ["inviter_id"], ["id"])
    op.add_column("project_collaborators", sa.Column("inviter_id", sa.BigInteger(), nullable=True))
    op.create_foreign_key("fk_project_collaborator_inviter", "project_collaborators", "users", ["inviter_id"], ["id"])
    op.create_table("project_team_grants",
        sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("team_id", sa.BigInteger(), sa.ForeignKey("organization_teams.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role", sa.String(20), nullable=False),
        sa.CheckConstraint("role IN ('contributor', 'editor', 'release_manager')", name="ck_project_team_grant_role"))
    op.create_table("project_ownership_transfers",
        sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("source_org_id", sa.BigInteger(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("target_org_id", sa.BigInteger(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("requester_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("recipient_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False))
    op.create_index("ix_project_ownership_transfers_recipient_id", "project_ownership_transfers", ["recipient_id"])


def downgrade():
    raise RuntimeError("Ownership data requires an operator-managed backup and rollback")
