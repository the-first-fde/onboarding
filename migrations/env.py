import os
from alembic import context
from hr_ops.persistence import Base, database
from hr_ops.settings import ConfigError, require_database_url
config = context.config
try:
    url = require_database_url(os.environ)
except ConfigError as exc:
    raise SystemExit(str(exc)) from None
if context.is_offline_mode():
    context.configure(url=url, target_metadata=Base.metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    try:
        engine, _ = database(url)
    except ConfigError as exc:
        raise SystemExit(str(exc)) from None
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
