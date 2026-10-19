"""Enforce ownership references, unique grants and microsecond message order."""

from alembic import op
from sqlalchemy import inspect, text

revision = "0002_integrity"
down_revision = "0001_initial"
branch_labels = None
depends_on = None
# Frozen reference map; no business data is deleted or reset.
REFERENCES = {
    "sessions": {"user_id": "users"},
    "members": {"space_id": "spaces", "user_id": "users"},
    "libraries": {"space_id": "spaces"},
    "library_access": {"library_id": "libraries", "user_id": "users"},
    "documents": {"library_id": "libraries", "uploader_id": "users"},
    "processing_jobs": {"document_id": "documents"},
    "chats": {"user_id": "users", "space_id": "spaces", "library_id": "libraries"},
    "messages": {"chat_id": "chats"},
    "use_requests": {"document_id": "documents", "user_id": "users"},
    "audit_events": {"space_id": "spaces", "actor_id": "users"},
}


def upgrade():
    connection = op.get_bind()
    for table, columns in REFERENCES.items():
        existing = {
            tuple(x["constrained_columns"])
            for x in inspect(connection).get_foreign_keys(table)
        }
        for column, target in columns.items():
            if (column,) not in existing:
                op.create_foreign_key(
                    "fk_" + table + "_" + column, table, target, [column], ["id"]
                )
    for table, name, columns in [
        ("members", "uq_member_space_user", ["space_id", "user_id"]),
        ("library_access", "uq_access_library_user", ["library_id", "user_id"]),
    ]:
        existing = {
            x["name"] for x in inspect(connection).get_unique_constraints(table)
        }
        if name not in existing:
            op.create_unique_constraint(name, table, columns)
    for table, columns in {
        "documents": ["created"],
        "chats": ["created"],
        "messages": ["created"],
        "processing_jobs": ["available_at", "lease_until"],
        "audit_events": ["created"],
        "sessions": ["expires"],
    }.items():
        for column in columns:
            nullable = "NULL" if column == "lease_until" else "NOT NULL"
            connection.execute(
                text(f"ALTER TABLE {table} MODIFY {column} DATETIME(6) {nullable}")
            )


def downgrade():
    raise RuntimeError("请通过经验证的前向迁移调整约束，不自动丢弃完整性保护。")
