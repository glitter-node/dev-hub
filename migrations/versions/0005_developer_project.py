"""Developer profiles, projects, catalog and managed media."""
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

revision = "0005_developer_project"
down_revision = "0004_theme_hue"
branch_labels = None
depends_on = None

TECHNOLOGIES = {
    "programming_language": "Python,PHP,JavaScript,TypeScript,Java,Kotlin,C,C++,C#,Go,Rust,Ruby,Swift".split(","),
    "framework": "FastAPI,Django,Flask,Laravel,Symfony,React,Vue,Angular,Svelte,Next.js,Nuxt,Spring Boot".split(","),
    "library": "SQLAlchemy,Jinja2".split(","),
    "database": "MariaDB,MySQL,PostgreSQL,SQLite,Redis,MongoDB".split(","),
    "infrastructure": "Linux,Nginx,Apache,Docker,Kubernetes".split(","),
    "cloud_devops": "GitHub Actions".split(","),
    "development_tool": "Git,VS Code".split(","),
    "protocol": "REST API,WebSocket,GraphQL".split(","),
    "other": "HTML,CSS".split(","),
}
CATEGORIES = [
    ("Web Application", "web-application"), ("Mobile Application", "mobile-application"),
    ("Desktop Application", "desktop-application"), ("Developer Tools", "developer-tools"),
    ("AI & Machine Learning", "ai-machine-learning"), ("Data & Analytics", "data-analytics"),
    ("Infrastructure", "infrastructure"), ("Security", "security"),
    ("Library & Framework", "library-framework"), ("Game Development", "game-development"),
    ("IoT & Embedded", "iot-embedded"), ("CLI & Automation", "cli-automation"),
    ("Education", "education"), ("Other", "other"),
]


def upgrade() -> None:
    existing = set(sa.inspect(op.get_bind()).get_table_names())
    if "media_assets" not in existing:
        op.create_table("media_assets", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("owner_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("storage_key", sa.String(80), unique=True, nullable=False), sa.Column("original_name", sa.String(255), nullable=False), sa.Column("input_mime", sa.String(40), nullable=False), sa.Column("encoded_mime", sa.String(40), nullable=False), sa.Column("file_size", sa.Integer(), nullable=False), sa.Column("width", sa.Integer(), nullable=False), sa.Column("height", sa.Integer(), nullable=False), sa.Column("state", sa.String(20), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False))
        op.create_index("ix_media_assets_owner_id", "media_assets", ["owner_id"])
        op.create_index("ix_media_assets_state", "media_assets", ["state"])
    if "categories" not in existing:
        op.create_table("categories", sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True), sa.Column("name", sa.String(100), nullable=False), sa.Column("slug", sa.String(100), unique=True, nullable=False), sa.Column("description", sa.Text(), nullable=False), sa.Column("icon", sa.String(40)), sa.Column("active", sa.Boolean(), nullable=False), sa.Column("sort_order", sa.Integer(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False))
    if "technologies" not in existing:
        op.create_table("technologies", sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True), sa.Column("name", sa.String(100), nullable=False), sa.Column("slug", sa.String(100), unique=True, nullable=False), sa.Column("kind", sa.String(40), nullable=False), sa.Column("description", sa.Text(), nullable=False), sa.Column("website_url", sa.String(500)), sa.Column("active", sa.Boolean(), nullable=False), sa.Column("sort_order", sa.Integer(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False))
    if "developer_profiles" not in existing:
        op.create_table("developer_profiles", sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.id"), primary_key=True), sa.Column("headline", sa.String(160), nullable=False), sa.Column("location", sa.String(120), nullable=False), sa.Column("company", sa.String(120), nullable=False), sa.Column("visibility", sa.String(10), nullable=False), sa.Column("avatar_media_id", sa.BigInteger(), sa.ForeignKey("media_assets.id")), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False))
        op.create_index("ix_developer_profiles_visibility_updated", "developer_profiles", ["visibility", "updated_at", "user_id"])
    if "developer_links" not in existing:
        op.create_table("developer_links", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("developer_profiles.user_id"), nullable=False), sa.Column("kind", sa.String(30), nullable=False), sa.Column("url", sa.String(500), nullable=False), sa.Column("sort_order", sa.Integer(), nullable=False))
        op.create_index("ix_developer_links_user_id", "developer_links", ["user_id"])
    if "developer_technologies" not in existing:
        op.create_table("developer_technologies", sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("developer_profiles.user_id"), primary_key=True), sa.Column("technology_id", sa.Integer(), sa.ForeignKey("technologies.id"), primary_key=True))
        op.create_index("ix_developer_technologies_technology_id", "developer_technologies", ["technology_id"])
    if "projects" not in existing:
        op.create_table("projects", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("owner_id", sa.BigInteger(), sa.ForeignKey("users.id"), nullable=False), sa.Column("name", sa.String(120), nullable=False), sa.Column("slug", sa.String(100), nullable=False), sa.Column("summary", sa.String(300), nullable=False), sa.Column("description", sa.Text(), nullable=False), sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id")), sa.Column("cover_media_id", sa.BigInteger(), sa.ForeignKey("media_assets.id")), sa.Column("repository_url", sa.String(500)), sa.Column("website_url", sa.String(500)), sa.Column("demo_url", sa.String(500)), sa.Column("documentation_url", sa.String(500)), sa.Column("license_name", sa.String(100), nullable=False), sa.Column("development_status", sa.String(20), nullable=False), sa.Column("visibility", sa.String(10), nullable=False), sa.Column("published_at", sa.DateTime()), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("updated_at", sa.DateTime(), nullable=False), sa.UniqueConstraint("owner_id", "slug", name="uq_projects_owner_slug"))
        op.create_index("ix_projects_category_id", "projects", ["category_id"])
        op.create_index("ix_projects_visibility_published", "projects", ["visibility", "published_at", "id"])
        op.create_index("ix_projects_owner_updated", "projects", ["owner_id", "updated_at", "id"])
    if "project_technologies" not in existing:
        op.create_table("project_technologies", sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id"), primary_key=True), sa.Column("technology_id", sa.Integer(), sa.ForeignKey("technologies.id"), primary_key=True))
        op.create_index("ix_project_technologies_technology_id", "project_technologies", ["technology_id"])
    if "project_images" not in existing:
        op.create_table("project_images", sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True), sa.Column("project_id", sa.BigInteger(), sa.ForeignKey("projects.id"), nullable=False), sa.Column("media_id", sa.BigInteger(), sa.ForeignKey("media_assets.id"), unique=True, nullable=False), sa.Column("alt_text", sa.String(200), nullable=False), sa.Column("sort_order", sa.Integer(), nullable=False))
        op.create_index("ix_project_images_project_id", "project_images", ["project_id"])

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    connection = op.get_bind()
    for order, (name, slug) in enumerate(CATEGORIES):
        connection.execute(sa.text("INSERT INTO categories (name, slug, description, active, sort_order, created_at, updated_at) SELECT :name, :slug, '', 1, :sort_order, :now, :now WHERE NOT EXISTS (SELECT 1 FROM categories WHERE slug = :slug)"), {"name": name, "slug": slug, "sort_order": order, "now": now})
    order = 0
    for kind, names in TECHNOLOGIES.items():
        for name in names:
            slug = name.lower().replace(" ", "-").replace("+", "-plus").replace("#", "-sharp").replace(".", "-")
            connection.execute(sa.text("INSERT INTO technologies (name, slug, kind, description, active, sort_order, created_at, updated_at) SELECT :name, :slug, :kind, '', 1, :sort_order, :now, :now WHERE NOT EXISTS (SELECT 1 FROM technologies WHERE slug = :slug)"), {"name": name, "slug": slug, "kind": kind, "sort_order": order, "now": now})
            order += 1
    for name in ("catalog.read", "catalog.manage", "content.read"):
        connection.execute(sa.text("INSERT INTO permissions (name) SELECT :name WHERE NOT EXISTS (SELECT 1 FROM permissions WHERE name = :name)"), {"name": name})
        connection.execute(sa.text("INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r JOIN permissions p ON p.name = :name WHERE r.name = 'administrator' AND NOT EXISTS (SELECT 1 FROM role_permissions rp WHERE rp.role_id = r.id AND rp.permission_id = p.id)"), {"name": name})


def downgrade() -> None:
    for name in ("project_images", "project_technologies", "projects", "developer_technologies", "developer_links", "developer_profiles", "technologies", "categories", "media_assets"):
        if sa.inspect(op.get_bind()).has_table(name):
            op.drop_table(name)
    connection = op.get_bind()
    for name in ("catalog.read", "catalog.manage", "content.read"):
        connection.execute(sa.text("DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE name = :name)"), {"name": name})
        connection.execute(sa.text("DELETE FROM permissions WHERE name = :name"), {"name": name})
