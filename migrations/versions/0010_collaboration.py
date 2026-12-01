from alembic import op
import sqlalchemy as sa

revision = "0010_collaboration"
down_revision = "0009_communication_schema_sync"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("organizations",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True, nullable=False),
        sa.Column("owner_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.Column("visibility", sa.String(10), nullable=False),
        sa.Column("created_at", sa.DateTime, nullable=False),
    )
    op.create_index("ix_organizations_owner_id", "organizations", ["owner_id"])
    op.create_table("organization_members",
        sa.Column("organization_id", sa.BigInteger(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True, nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
    )
    op.create_table("organization_invites",
        sa.Column("organization_id", sa.BigInteger(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True, nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
    )
    op.create_table("organization_teams",
        sa.Column("id", sa.BigInteger, primary_key=True, autoincrement=True, nullable=False),
        sa.Column("organization_id", sa.BigInteger(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
    )
    op.create_index("ix_organization_teams_organization_id", "organization_teams", ["organization_id"])
    op.create_table("organization_team_members",
        sa.Column("team_id", sa.BigInteger(), sa.ForeignKey("organization_teams.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True, nullable=False),
    )
    op.create_table("organization_projects",
        sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("organization_id", sa.BigInteger(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
    )
    op.create_index("ix_organization_projects_organization_id", "organization_projects", ["organization_id"])
    op.create_table("project_collaborators",
        sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True, nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("accepted", sa.Boolean, nullable=False),
    )


def downgrade():
    raise RuntimeError("Collaboration data requires an operator-managed backup and rollback")
