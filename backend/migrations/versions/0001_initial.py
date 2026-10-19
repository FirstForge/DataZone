"""Initial DataZone business schema, frozen 2026-10-19."""

from alembic import op
from sqlalchemy import text, inspect

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    conn = op.get_bind()
    if "audit_events" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE audit_events (\n\tid VARCHAR(36) NOT NULL, \n\tspace_id INTEGER NOT NULL, \n\tactor_id INTEGER NOT NULL, \n\taction VARCHAR(300) NOT NULL, \n\tcreated DATETIME(6) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
        conn.execute(
            text("CREATE INDEX ix_audit_events_space_id ON audit_events (space_id)")
        )
    if "chats" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE chats (\n\tid VARCHAR(36) NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\tspace_id INTEGER NOT NULL, \n\tlibrary_id INTEGER, \n\ttitle VARCHAR(100) NOT NULL, \n\tcreated DATETIME(6) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
        conn.execute(text("CREATE INDEX ix_chats_user_id ON chats (user_id)"))
        conn.execute(text("CREATE INDEX ix_chats_space_id ON chats (space_id)"))
    if "documents" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE documents (\n\tid VARCHAR(36) NOT NULL, \n\tlibrary_id INTEGER NOT NULL, \n\tuploader_id INTEGER NOT NULL, \n\ttitle VARCHAR(240) NOT NULL, \n\tcontent MEDIUMTEXT NOT NULL, \n\tsource_url VARCHAR(2048) NOT NULL, \n\tfilename VARCHAR(240) NOT NULL, \n\tstorage_key VARCHAR(64) NOT NULL, \n\tkind VARCHAR(20) NOT NULL, \n\tstatus VARCHAR(20) NOT NULL, \n\terror VARCHAR(500) NOT NULL, \n\tcreated DATETIME(6) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
        conn.execute(text("CREATE INDEX ix_documents_status ON documents (status)"))
        conn.execute(
            text("CREATE INDEX ix_documents_library_id ON documents (library_id)")
        )
    if "libraries" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE libraries (\n\tid INTEGER NOT NULL AUTO_INCREMENT, \n\tspace_id INTEGER NOT NULL, \n\tname VARCHAR(100) NOT NULL, \n\tdescription VARCHAR(300) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
        conn.execute(text("CREATE INDEX ix_libraries_space_id ON libraries (space_id)"))
    if "library_access" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE library_access (\n\tid INTEGER NOT NULL AUTO_INCREMENT, \n\tlibrary_id INTEGER NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\tdownload BOOL NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX ix_library_access_library_id ON library_access (library_id)"
            )
        )
        conn.execute(
            text("CREATE INDEX ix_library_access_user_id ON library_access (user_id)")
        )
    if "members" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE members (\n\tid INTEGER NOT NULL AUTO_INCREMENT, \n\tspace_id INTEGER NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\t`role` VARCHAR(20) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
        conn.execute(text("CREATE INDEX ix_members_space_id ON members (space_id)"))
        conn.execute(text("CREATE INDEX ix_members_user_id ON members (user_id)"))
    if "messages" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE messages (\n\tid VARCHAR(36) NOT NULL, \n\tchat_id VARCHAR(36) NOT NULL, \n\t`role` VARCHAR(20) NOT NULL, \n\tcontent MEDIUMTEXT NOT NULL, \n\tcitations JSON NOT NULL, \n\tmode VARCHAR(30) NOT NULL, \n\tcreated DATETIME(6) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
        conn.execute(text("CREATE INDEX ix_messages_chat_id ON messages (chat_id)"))
    if "processing_jobs" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE processing_jobs (\n\tid VARCHAR(36) NOT NULL, \n\tdocument_id VARCHAR(36) NOT NULL, \n\tstatus VARCHAR(20) NOT NULL, \n\tattempts INTEGER NOT NULL, \n\tavailable_at DATETIME(6) NOT NULL, \n\tlease_until DATETIME(6), \n\terror VARCHAR(500) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX ix_processing_jobs_document_id ON processing_jobs (document_id)"
            )
        )
        conn.execute(
            text("CREATE INDEX ix_processing_jobs_status ON processing_jobs (status)")
        )
    if "sessions" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE sessions (\n\tid VARCHAR(64) NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\texpires DATETIME(6) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
    if "spaces" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE spaces (\n\tid INTEGER NOT NULL AUTO_INCREMENT, \n\tname VARCHAR(100) NOT NULL, \n\tkind VARCHAR(20) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
    if "use_requests" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE use_requests (\n\tid VARCHAR(36) NOT NULL, \n\tdocument_id VARCHAR(36) NOT NULL, \n\tuser_id INTEGER NOT NULL, \n\tstatus VARCHAR(20) NOT NULL, \n\treason VARCHAR(500) NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
    if "users" not in inspect(conn).get_table_names():
        conn.execute(
            text(
                "\nCREATE TABLE users (\n\tid INTEGER NOT NULL AUTO_INCREMENT, \n\tname VARCHAR(100) NOT NULL, \n\tplan VARCHAR(20) NOT NULL, \n\tsettings JSON NOT NULL, \n\tPRIMARY KEY (id)\n)\n\n"
            )
        )
    # Upgrade the local preview database created before migrations were introduced.
    columns = {x["name"] for x in inspect(conn).get_columns("documents")}
    if "filename" not in columns:
        conn.execute(
            text(
                "ALTER TABLE documents ADD filename VARCHAR(240) NOT NULL DEFAULT '', ADD storage_key VARCHAR(64) NOT NULL DEFAULT ''"
            )
        )
    indexes = {x["name"] for x in inspect(conn).get_indexes("documents")}
    if "documents_fulltext" not in indexes:
        conn.execute(
            text(
                "CREATE FULLTEXT INDEX documents_fulltext ON documents(title,content) WITH PARSER ngram"
            )
        )


def downgrade():
    raise RuntimeError("DataZone 初始迁移不支持破坏性自动降级；请先备份。")
