"""Persist provider model catalog and space-owned search settings."""

from alembic import op
import sqlalchemy as sa

revision = "0005_model_catalog_search"
down_revision = "0004_chat_lifecycle"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("model_profiles", sa.Column("models", sa.JSON(), nullable=True))
    op.create_table(
        "search_profiles",
        sa.Column(
            "space_id", sa.Integer(), sa.ForeignKey("spaces.id"), primary_key=True
        ),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("secret_ref", sa.String(64), nullable=False, server_default=""),
    )


def downgrade():
    op.drop_table("search_profiles")
    op.drop_column("model_profiles", "models")
