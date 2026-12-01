from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

class Base(DeclarativeBase):
    pass

def make_engine(settings):
    url = settings.database_url.get_secret_value()
    if not url.startswith("mysql+pymysql://"):
        raise ValueError("MariaDB connection URL required")
    return create_engine(url, pool_size=settings.db_pool_size, max_overflow=settings.db_max_overflow, pool_timeout=settings.db_pool_timeout, pool_recycle=settings.db_pool_recycle, pool_pre_ping=settings.db_pool_pre_ping, echo=settings.db_echo, hide_parameters=True, connect_args={"charset": "utf8mb4", "connect_timeout": settings.db_connect_timeout})

def session_factory(engine):
    return sessionmaker(engine, expire_on_commit=False)

def check_database(engine):
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
