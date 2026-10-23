from alembic import context
from backend.db import engine, Base
from backend import models, auth_models, model_config, search

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
