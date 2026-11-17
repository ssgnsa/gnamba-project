"""Database configuration and session management."""
import os
from pathlib import Path
from urllib.parse import urlparse, urlunparse

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL doit être défini explicitement; aucun DSN PostgreSQL "
        "implicite n'est autorisé"
    )

# Si l'URL est PostgreSQL et ne contient pas de mot de passe, l'injecter
# depuis POSTGRES_PASSWORD pour éviter les erreurs d'authentification psycopg2
# ("fe_sendauth: no password supplied") lorsque DATABASE_URL est fourni
# par l'environnement sans le champ password.
if DATABASE_URL.startswith("postgresql://"):
    _parsed = urlparse(DATABASE_URL)
    if _parsed.password is None:
        _password = os.getenv("POSTGRES_PASSWORD")
        if _password:
            _netloc = f"{_parsed.username}:{_password}@{_parsed.hostname}"
            if _parsed.port:
                _netloc += f":{_parsed.port}"
            DATABASE_URL = urlunparse(_parsed._replace(netloc=_netloc))

_engine_options = {
    "echo": os.getenv("SQL_ECHO", "false").lower() == "true",
    "pool_pre_ping": True,
}

# SQLAlchemy's defaults are too small and too implicit for production tuning.
# Keep SQLite test fixtures compatible while exposing the PostgreSQL pool as
# deployment settings.
if not DATABASE_URL.startswith("sqlite"):
    _engine_options.update(
        pool_size=max(1, int(os.getenv("DB_POOL_SIZE", "10"))),
        max_overflow=max(0, int(os.getenv("DB_MAX_OVERFLOW", "20"))),
        pool_timeout=max(1, int(os.getenv("DB_POOL_TIMEOUT_SECONDS", "30"))),
        pool_recycle=max(0, int(os.getenv("DB_POOL_RECYCLE_SECONDS", "1800"))),
        pool_use_lifo=True,
    )

engine = create_engine(DATABASE_URL, **_engine_options)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

# Import models to register them with Base.metadata
# This is needed for Alembic autogenerate to work
# Models are imported in alembic/env.py instead to avoid circular imports
# from app.models import (
#     ProjectModel, User, Party,
#     FoncierVillage, FoncierLotissement, FoncierIlot, FoncierLot,
#     FoncierAttestation, FoncierAttestationTemoin, UserVillageAccess, ActivityLog
# )


def get_db():
    """Dependency for database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
