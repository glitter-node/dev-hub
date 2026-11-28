"""Discovery and social relationships."""
from alembic import op
import sqlalchemy as sa

revision = "0006_discovery_social"
down_revision = "0005_developer_project"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = set(sa.inspect(op.get_bind()).get_table_names())
    if "developer_follows" not in existing:
        op.create_table("developer_follows", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("follower_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("following_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.UniqueConstraint("follower_id", "following_id", name="uq_developer_follows_pair"), sa.CheckConstraint("follower_id <> following_id", name="ck_developer_follows_not_self"))
        op.create_index("ix_developer_follows_following", "developer_follows", ["following_id", "created_at"])
        op.create_index("ix_developer_follows_follower", "developer_follows", ["follower_id", "created_at"])
    if "project_likes" not in existing:
        op.create_table("project_likes", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id"), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.UniqueConstraint("user_id", "project_id", name="uq_project_likes_pair"))
        op.create_index("ix_project_likes_project", "project_likes", ["project_id"])
        op.create_index("ix_project_likes_user", "project_likes", ["user_id", "created_at"])
    if "project_bookmarks" not in existing:
        op.create_table("project_bookmarks", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id"), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.UniqueConstraint("user_id", "project_id", name="uq_project_bookmarks_pair"))
        op.create_index("ix_project_bookmarks_project", "project_bookmarks", ["project_id"])
        op.create_index("ix_project_bookmarks_user", "project_bookmarks", ["user_id", "created_at"])
    if "social_activities" not in existing:
        op.create_table("social_activities", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("actor_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id"), nullable=False), sa.Column("event_type", sa.String(40), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False))
        op.create_index("ix_social_activities_actor_created", "social_activities", ["actor_id", "created_at", "id"])
        op.create_index("ix_social_activities_project_created", "social_activities", ["project_id", "created_at"])
    connection = op.get_bind()
    for name in ("social.read", "social.manage"):
        connection.execute(sa.text("INSERT INTO permissions (name) SELECT :name WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE name = :name)"), {"name": name})
        connection.execute(sa.text("INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name = :name WHERE r.name = 'administrator' AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id)"), {"name": name})


def downgrade() -> None:
    for name in ("social_activities", "project_bookmarks", "project_likes", "developer_follows"):
        if sa.inspect(op.get_bind()).has_table(name):
            op.drop_table(name)
    connection = op.get_bind()
    for name in ("social.read", "social.manage"):
        connection.execute(sa.text("DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE name = :name)"), {"name": name})
        connection.execute(sa.text("DELETE FROM permissions WHERE name = :name"), {"name": name})
