"""Add the developer role to the existing RBAC catalog."""

from alembic import op
import sqlalchemy as sa

revision = "0002_developer_role"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    role_id = connection.scalar(sa.text("SELECT id FROM roles WHERE name = 'developer'"))
    if role_id is None:
        connection.execute(sa.text("INSERT INTO roles (name) VALUES ('developer')"))
        role_id = connection.scalar(sa.text("SELECT id FROM roles WHERE name = 'developer'"))
    for permission_id in (1, 2):
        exists = connection.scalar(sa.text("SELECT 1 FROM role_permissions WHERE role_id = :role_id AND permission_id = :permission_id"), {"role_id": role_id, "permission_id": permission_id})
        if not exists:
            connection.execute(sa.text("INSERT INTO role_permissions (role_id, permission_id) VALUES (:role_id, :permission_id)"), {"role_id": role_id, "permission_id": permission_id})


def downgrade() -> None:
    connection = op.get_bind()
    role_id = connection.scalar(sa.text("SELECT id FROM roles WHERE name = 'developer'"))
    if role_id is not None:
        connection.execute(sa.text("DELETE FROM user_roles WHERE role_id = :role_id"), {"role_id": role_id})
        connection.execute(sa.text("DELETE FROM role_permissions WHERE role_id = :role_id"), {"role_id": role_id})
        connection.execute(sa.text("DELETE FROM roles WHERE id = :role_id"), {"role_id": role_id})
