"""Space-owned model profiles; keys are references to the system credential store."""

from alembic import op
import sqlalchemy as sa

revision = "0003_model_connections"
down_revision = "0002_integrity"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "model_profiles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("space_id", sa.Integer(), sa.ForeignKey("spaces.id"), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.Column("secret_ref", sa.String(64), nullable=False),
    )
    op.create_index("ix_model_profiles_space_id", "model_profiles", ["space_id"])
    op.create_table(
        "model_selections",
        sa.Column(
            "space_id", sa.Integer(), sa.ForeignKey("spaces.id"), primary_key=True
        ),
        sa.Column(
            "profile_id",
            sa.String(36),
            sa.ForeignKey("model_profiles.id"),
            nullable=True,
        ),
    )
    op.add_column(
        "messages",
        sa.Column("model_label", sa.String(240), nullable=False, server_default=""),
    )


def downgrade():
    op.drop_column("messages", "model_label")
    op.drop_table("model_selections")
    op.drop_table("model_profiles")
