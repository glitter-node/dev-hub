from alembic import op
import sqlalchemy as sa

revision = "0007_release_management"
down_revision = "0006_discovery_social"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not any(column["name"] == "details" for column in sa.inspect(op.get_bind()).get_columns("audit_logs")):
        op.add_column("audit_logs", sa.Column("details", sa.String(500), nullable=True))
    if not sa.inspect(op.get_bind()).has_table("releases"):
        op.create_table("releases", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id"), nullable=False), sa.Column("version", sa.String(200), nullable=False), sa.Column("title", sa.String(160), nullable=False), sa.Column("summary", sa.String(500), nullable=False), sa.Column("notes", sa.Text(), nullable=False), sa.Column("status", sa.String(20), nullable=False), sa.Column("release_type", sa.String(20), nullable=False), sa.Column("visibility", sa.String(10), nullable=False), sa.Column("downloads", sa.BigInteger(), nullable=False), sa.Column("restricted", sa.Boolean(), nullable=False), sa.Column("restriction_reason", sa.String(500)), sa.Column("published_at", sa.DateTime()), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False), sa.Column("created_by", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("updated_by", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.UniqueConstraint("project_id", "version", name="uq_releases_project_version"))
        op.create_index("ix_releases_project_id", "releases", ["project_id"])
        op.create_index("ix_releases_project_status", "releases", ["project_id", "status", "published_at", "id"])
    if not sa.inspect(op.get_bind()).has_table("release_assets"):
        op.create_table("release_assets", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("release_id", sa.BigInteger(), sa.ForeignKey("releases.id"), nullable=False), sa.Column("kind", sa.String(10), nullable=False), sa.Column("display_name", sa.String(160), nullable=False), sa.Column("original_name", sa.String(255)), sa.Column("storage_key", sa.String(64), unique=True), sa.Column("external_url", sa.String(1000)), sa.Column("media_type", sa.String(100)), sa.Column("file_size", sa.BigInteger()), sa.Column("sha256", sa.String(64)), sa.Column("description", sa.String(500), nullable=False), sa.Column("sort_order", sa.Integer(), nullable=False), sa.Column("downloads", sa.BigInteger(), nullable=False), sa.Column("clicks", sa.BigInteger(), nullable=False), sa.Column("restricted", sa.Boolean(), nullable=False), sa.Column("restriction_reason", sa.String(500)), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False))
        op.create_index("ix_release_assets_release_id", "release_assets", ["release_id"])
        op.create_index("ix_release_assets_release_order", "release_assets", ["release_id", "sort_order", "id"])
    if not sa.inspect(op.get_bind()).has_table("release_changelog"):
        op.create_table("release_changelog", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("release_id", sa.BigInteger(), sa.ForeignKey("releases.id"), nullable=False), sa.Column("category", sa.String(20), nullable=False), sa.Column("description", sa.String(1000), nullable=False), sa.Column("sort_order", sa.Integer(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False))
        op.create_index("ix_release_changelog_release_id", "release_changelog", ["release_id"])
        op.create_index("ix_release_changelog_release_order", "release_changelog", ["release_id", "sort_order", "id"])
    if not sa.inspect(op.get_bind()).has_table("release_file_cleanup"):
        op.create_table("release_file_cleanup", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("storage_key", sa.String(64), nullable=False, unique=True), sa.Column("created_at", sa.DateTime(), nullable=False))
    if not any(column["name"] == "release_id" for column in sa.inspect(op.get_bind()).get_columns("social_activities")):
        op.add_column("social_activities", sa.Column("release_id", sa.BigInteger(), nullable=True))
    inspector = sa.inspect(op.get_bind())
    if not any(set(item.get("constrained_columns") or ()) == {"release_id"} for item in inspector.get_foreign_keys("social_activities")):
        op.create_foreign_key("fk_social_activities_release_id", "social_activities", "releases", ["release_id"], ["id"])
    if not any(set(item.get("column_names") or ()) == {"release_id"} for item in inspector.get_unique_constraints("social_activities")):
        op.create_unique_constraint("uq_social_activities_release_id", "social_activities", ["release_id"])
    connection = op.get_bind()
    connection.execute(sa.text("INSERT INTO permissions (name) SELECT :name WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE name = :name)"), {"name": "release.manage"})
    connection.execute(sa.text("INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name = :name WHERE r.name = 'administrator' AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id)"), {"name": "release.manage"})


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    for constraint in inspector.get_unique_constraints("social_activities"):
        if set(constraint.get("column_names") or ()) == {"release_id"} and constraint.get("name"):
            op.drop_constraint(constraint["name"], "social_activities", type_="unique")
    for constraint in inspector.get_foreign_keys("social_activities"):
        if set(constraint.get("constrained_columns") or ()) == {"release_id"} and constraint.get("name"):
            op.drop_constraint(constraint["name"], "social_activities", type_="foreignkey")
    op.drop_column("social_activities", "release_id")
    for table in ("release_file_cleanup", "release_changelog", "release_assets", "releases"):
        op.drop_table(table)
    op.drop_column("audit_logs", "details")
    connection = op.get_bind()
    connection.execute(sa.text("DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE name = :name)"), {"name": "release.manage"})
    connection.execute(sa.text("DELETE FROM permissions WHERE name = :name"), {"name": "release.manage"})
