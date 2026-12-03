import pytest

from app import config


def _settings(monkeypatch, **env):
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    config.get_settings.cache_clear()
    try:
        return config.get_settings()
    finally:
        config.get_settings.cache_clear()


def test_production_refuses_default_secret(monkeypatch):
    with pytest.raises(RuntimeError):
        _settings(monkeypatch, APP_ENV="production", SECRET_KEY="change-me")
    with pytest.raises(RuntimeError):
        _settings(monkeypatch, APP_ENV="production", SECRET_KEY="short")


def test_production_accepts_strong_secret(monkeypatch):
    s = _settings(monkeypatch, APP_ENV="production", SECRET_KEY="x" * 40)
    assert s.app_env == "production"


def test_teaching_week_constants():
    assert config.MINUTES_PER_DAY == 545
    assert config.MINUTES_PER_WEEK == 2725


@pytest.mark.parametrize(
    "given",
    [
        "postgres://u:p@host.neon.tech/db?sslmode=require",
        "postgresql://u:p@host.neon.tech/db?sslmode=require",
        "postgresql+psycopg://u:p@host.neon.tech/db?sslmode=require",
    ],
)
def test_hosted_database_urls_use_psycopg(monkeypatch, given):
    s = _settings(monkeypatch, DATABASE_URL=given)
    assert s.database_url == "postgresql+psycopg://u:p@host.neon.tech/db?sslmode=require"


def test_migrations_use_unpooled_url_when_given(monkeypatch):
    pooled = "postgresql://u:p@ep-x-pooler.us-east-1.aws.neon.tech/db?sslmode=require"
    direct = "postgresql://u:p@ep-x.us-east-1.aws.neon.tech/db?sslmode=require"
    s = _settings(monkeypatch, DATABASE_URL=pooled, DATABASE_URL_UNPOOLED=direct)
    assert s.database_url.startswith("postgresql+psycopg://") and "-pooler" in s.database_url
    assert s.migration_url == "postgresql+psycopg://u:p@ep-x.us-east-1.aws.neon.tech/db?sslmode=require"


def test_migrations_fall_back_to_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL_UNPOOLED", raising=False)
    s = _settings(monkeypatch, DATABASE_URL="postgresql://u:p@localhost/db")
    assert s.migration_url == s.database_url


def test_pooler_disables_prepared_statements():
    from app.db import connect_args

    assert connect_args("postgresql+psycopg://u:p@ep-x-pooler.us-east-1.aws.neon.tech/db") == {
        "prepare_threshold": None
    }
    assert connect_args("postgresql+psycopg://u:p@ep-x.us-east-1.aws.neon.tech/db") == {}
    assert connect_args("postgresql+psycopg://u:p@127.0.0.1:5433/db") == {}
