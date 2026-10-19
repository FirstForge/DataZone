"""Persistent per-owner chat archive and pin state."""

from alembic import op
import sqlalchemy as sa

revision = "0004_chat_lifecycle"
down_revision = "0003_model_connections"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "chats",
        sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "chats",
        sa.Column("pinned", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(
        "ix_chats_owner_state", "chats", ["user_id", "space_id", "archived", "pinned"]
    )


def downgrade():
    op.drop_index("ix_chats_owner_state", table_name="chats")
    op.drop_column("chats", "pinned")
    op.drop_column("chats", "archived")
