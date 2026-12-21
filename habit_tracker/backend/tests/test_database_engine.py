import pytest

from app.config import load_settings
from app.database.db import build_engine


@pytest.mark.parametrize(
    "raw_url",
    [
        "postgres://user:secret@db.example.com:5432/postgres",
        "postgresql://user:secret@db.example.com:5432/postgres",
    ],
)
def test_hosting_provider_postgres_urls_are_normalized_to_psycopg_driver(monkeypatch, raw_url):
    monkeypatch.setenv("DATABASE_URL", raw_url)

    settings = load_settings()

    assert settings.database_url == "postgresql+psycopg://user:secret@db.example.com:5432/postgres"


def test_explicit_driver_and_sqlite_urls_are_left_untouched(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@h:6543/postgres?sslmode=require")
    assert load_settings().database_url == "postgresql+psycopg://u:p@h:6543/postgres?sslmode=require"

    monkeypatch.setenv("DATABASE_URL", "sqlite:////tmp/custom.db")
    assert load_settings().database_url == "sqlite:////tmp/custom.db"


def test_postgres_engine_uses_psycopg_with_pool_pre_ping():
    engine = build_engine("postgresql+psycopg://user:secret@db.example.com:5432/postgres")
    try:
        assert engine.dialect.name == "postgresql"
        assert engine.dialect.driver == "psycopg"
        assert engine.pool._pre_ping is True
    finally:
        engine.dispose()


def test_sqlite_engine_enforces_foreign_keys(tmp_path):
    engine = build_engine(f"sqlite:///{tmp_path / 'fk.db'}")
    try:
        with engine.connect() as conn:
            assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
    finally:
        engine.dispose()
