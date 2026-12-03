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
