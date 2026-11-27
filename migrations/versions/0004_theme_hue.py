from alembic import op
import sqlalchemy as sa

revision = "0004_theme_hue"
down_revision = "0003_email_change"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("user_profiles")}
    if "theme_hue" not in columns:
        op.add_column("user_profiles", sa.Column("theme_hue", sa.Integer(), nullable=True))


def downgrade() -> None:
    columns = {item["name"] for item in sa.inspect(op.get_bind()).get_columns("user_profiles")}
    if "theme_hue" in columns:
        op.drop_column("user_profiles", "theme_hue")
