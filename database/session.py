import logging
import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from dotenv import dotenv_values
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.pool import NullPool

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_SQLITE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "calmmind.db")

for _env_file in (".env", ".env.local"):
    _env_path = os.path.join(BASE_DIR, _env_file)
    if os.path.exists(_env_path):
        for _k, _v in dotenv_values(_env_path).items():
            if _v and not os.environ.get(_k):
                os.environ[_k] = _v

logger = logging.getLogger("calmmind.db")


def validate_database_config() -> str:
    """
    Validates DATABASE_URL configuration.
    Fails fast at startup if ENVIRONMENT=production and DATABASE_URL is missing.
    """
    env = os.getenv("ENVIRONMENT", "development").strip().lower()
    db_url = os.getenv("DATABASE_URL", "").strip()
    if env == "production" and not db_url:
        raise RuntimeError(
            "CRITICAL: DATABASE_URL must be set when ENVIRONMENT=production."
        )
    return db_url


def strip_channel_binding(db_url: str) -> str:
    """
    Removes channel_binding query parameters (e.g. channel_binding=require) while
    preserving sslmode=require for environments whose OpenSSL/libpq stack rejects channel binding.
    """
    parts = urlsplit(db_url)
    params = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if k.lower() != "channel_binding"
    ]
    if not any(k.lower() == "sslmode" for k, _ in params):
        params.append(("sslmode", "require"))
    new_query = urlencode(params)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))


def _is_ssl_or_channel_binding_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        needle in msg
        for needle in ("channel_binding", "channel binding", "ssl", "tls", "scram", "certificate")
    )


def get_database_url(prefer_unpooled: bool = False) -> str:
    """
    Resolve the SQLAlchemy database URL from environment variables.
    Supports Neon / PostgreSQL via DATABASE_URL (and DATABASE_URL_UNPOOLED for Alembic),
    or falls back to local SQLite in non-production environments.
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

    validate_database_config()

    db_path = os.getenv("DATABASE_PATH", "").strip()
    if db_path:
        abs_path = os.path.abspath(db_path)
        return f"sqlite:///{abs_path}"

    return f"sqlite:///{DEFAULT_SQLITE_PATH}"


def _build_engine(db_url: str, null_pool: bool = False):
    if db_url.startswith("sqlite"):
        eng = create_engine(
            db_url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return eng

    kwargs = {"pool_pre_ping": True}
    if null_pool:
        kwargs["poolclass"] = NullPool
    else:
        kwargs["pool_recycle"] = 300
    return create_engine(db_url, **kwargs)


def create_resilient_engine(db_url: str, null_pool: bool = False):
    """
    Builds a SQLAlchemy engine and automatically strips channel_binding=require
    (keeping sslmode=require) if the initial TLS/channel-binding handshake fails.
    """
    eng = _build_engine(db_url, null_pool=null_pool)
    if not db_url.startswith("sqlite") and "channel_binding=" in db_url.lower():
        try:
            with eng.connect():
                pass
        except Exception as exc:
            if _is_ssl_or_channel_binding_error(exc):
                logger.warning(
                    "PostgreSQL SSL/channel_binding handshake failed; retrying without channel_binding while keeping sslmode=require."
                )
                eng.dispose()
                fallback_url = strip_channel_binding(db_url)
                return _build_engine(fallback_url, null_pool=null_pool)
    return eng


DATABASE_URL = get_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite")
engine = create_resilient_engine(DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
