"""資料庫連線：沿用課堂 W13 的做法，依 DATABASE_URL 切換 SQLite／PostgreSQL。"""
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker


def normalize_url(url: str) -> str:
    """把 postgres:// 或 postgresql:// 交給 psycopg3 驅動。"""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def get_database_url() -> str:
    url = os.getenv("DATABASE_URL", "").strip()
    env = os.getenv("APP_ENV", "development").lower()
    if env == "production":
        if not url.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
            raise RuntimeError("Production needs a PostgreSQL DATABASE_URL")
        if "sslmode=" not in url.lower():
            raise RuntimeError("PostgreSQL DATABASE_URL needs an SSL parameter (e.g. sslmode=require)")
        return normalize_url(url)
    if url:
        if url.startswith(("postgres://", "postgresql://", "postgresql+psycopg://", "sqlite:///")):
            return normalize_url(url)
        raise RuntimeError("DATABASE_URL must use SQLite or PostgreSQL")
    path = os.getenv("SQLITE_DB_PATH", "./pikmin_demo.db")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{path}"


DATABASE_URL = get_database_url()
IS_SQLITE = DATABASE_URL.startswith("sqlite:")

_engine_options: dict = {"pool_pre_ping": True}
if IS_SQLITE:
    _engine_options["connect_args"] = {"check_same_thread": False}
else:
    _engine_options.update(pool_size=2, max_overflow=1, pool_recycle=300, pool_timeout=15)

engine = create_engine(DATABASE_URL, **_engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db
