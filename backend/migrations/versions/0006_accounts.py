"""Real accounts, isolated instance initialization and one-time account links."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

revision = "0006_accounts"
down_revision = "0005_model_catalog_search"
branch_labels = depends_on = None


def upgrade():
    op.add_column("users", sa.Column("username", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_users_username", "users", ["username"])
    op.add_column(
        "users",
        sa.Column("password_hash", sa.String(512), nullable=False, server_default=""),
    )
    op.add_column(
        "users",
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "users",
        sa.Column(
            "instance_admin", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    op.create_table(
        "instance_state",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("initialized", sa.Boolean(), nullable=False),
        sa.Column("setup_hash", sa.String(64), nullable=False),
    )
    op.execute("INSERT INTO instance_state (id,initialized,setup_hash) VALUES (1,0,'')")
    op.create_table(
        "account_links",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("space_id", sa.Integer(), sa.ForeignKey("spaces.id"), nullable=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("expires", DATETIME(fsp=6), nullable=False),
        sa.Column("consumed", sa.Boolean(), nullable=False),
        sa.Column("revoked", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "login_attempts",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("count", sa.Integer(), nullable=False),
        sa.Column("window", DATETIME(fsp=6), nullable=False),
    )


def downgrade():
    raise RuntimeError("账号升级不支持破坏性回退，请使用经过验证的备份恢复。")
