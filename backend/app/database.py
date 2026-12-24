from fastapi import Request
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from .config import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(database_url: str):
    kwargs = {"pool_pre_ping": True}
    if database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if database_url in {"sqlite:///:memory:", "sqlite://"}:
            kwargs["poolclass"] = StaticPool
    elif database_url.startswith("postgresql") and get_settings().database_sslmode:
        kwargs["connect_args"] = {"sslmode": get_settings().database_sslmode}
    return create_engine(database_url, **kwargs)


settings = get_settings()
engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db(request: Request):
    existing = getattr(request.state, "db", None)
    if existing is not None:
        yield existing
        return
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
