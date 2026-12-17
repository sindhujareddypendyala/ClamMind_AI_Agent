import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SQLITE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calmmind.db")

load_dotenv(os.path.join(BASE_DIR, ".env"))
load_dotenv(os.path.join(BASE_DIR, ".env.local"), override=False)


def get_database_url(prefer_unpooled: bool = False) -> str:
    """
    Resolve the SQLAlchemy database URL from environment variables.
    Supports Neon / PostgreSQL via DATABASE_URL (and DATABASE_URL_UNPOOLED for Alembic),
    or falls back to local SQLite.
    """
    db_url = ""
    if prefer_unpooled:
        db_url = os.getenv("DATABASE_URL_UNPOOLED", "").strip()
    if not db_url:
        db_url = os.getenv("DATABASE_URL", "").strip()
    if db_url:
        # Neon / Render sometimes provide postgres:// instead of postgresql://
        if db_url.startswith("postgres://"):
            db_url = "postgresql://" + db_url[len("postgres://"):]
        return db_url

    db_path = os.getenv("DATABASE_PATH", "").strip()
    if db_path:
        abs_path = os.path.abspath(db_path)
        return f"sqlite:///{abs_path}"

    return f"sqlite:///{DEFAULT_SQLITE_PATH}"


DATABASE_URL = get_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")

if IS_SQLITE:
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
else:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=300,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
