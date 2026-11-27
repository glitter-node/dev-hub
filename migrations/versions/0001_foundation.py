"""Platform foundation tables and initial RBAC catalog."""
from alembic import op
import sqlalchemy as sa
from app.core.database import Base
import app.core.models

revision = "0001_foundation"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    Base.metadata.create_all(bind=op.get_bind())
    roles = sa.table("roles", sa.column("id", sa.Integer), sa.column("name", sa.String))
    permissions = sa.table("permissions", sa.column("id", sa.Integer), sa.column("name", sa.String))
    role_permissions = sa.table("role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer))
    role_names = ["member", "moderator", "administrator"]
    permission_names = ["account.read", "account.update", "admin.access", "users.read", "users.manage", "roles.read", "roles.manage", "audit.read"]
    op.bulk_insert(roles, [{"id": i, "name": name} for i, name in enumerate(role_names, 1)])
    op.bulk_insert(permissions, [{"id": i, "name": name} for i, name in enumerate(permission_names, 1)])
    grants = {1: [1, 2], 2: [1, 2, 4], 3: list(range(1, 9))}
    op.bulk_insert(role_permissions, [{"role_id": role, "permission_id": permission} for role, permissions_for_role in grants.items() for permission in permissions_for_role])

def downgrade():
    for table in reversed(Base.metadata.sorted_tables):
        op.drop_table(table.name)
