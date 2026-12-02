from logging.config import fileConfig
from alembic import context
from sqlalchemy import engine_from_config, pool
from app.core.config import get_settings
from app.core.database import Base
import app.core.models

config = context.config
provided_connection = config.attributes.get("connection")
if provided_connection is None:
    config.set_main_option("sqlalchemy.url", get_settings().database_url.get_secret_value().replace("%", "%%"))
target_metadata = Base.metadata

def run_migrations_offline():
    context.configure(url=get_settings().database_url.get_secret_value(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online():
    if provided_connection is not None:
        context.configure(connection=provided_connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = engine_from_config(config.get_section(config.config_ini_section), prefix="sqlalchemy.", poolclass=pool.NullPool, connect_args={"charset": "utf8mb4"})
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
