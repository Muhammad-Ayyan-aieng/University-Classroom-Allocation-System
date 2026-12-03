from datetime import time
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Teaching week (SRS 3.4, decision D9). Fixed by the confirmed requirements.
TEACHING_DAYS = ("MON", "TUE", "WED", "THU", "FRI")
DAY_START = time(8, 30)
DAY_END = time(17, 35)
MINUTES_PER_DAY = (DAY_END.hour * 60 + DAY_END.minute) - (DAY_START.hour * 60 + DAY_START.minute)  # 545
MINUTES_PER_WEEK = MINUTES_PER_DAY * len(TEACHING_DAYS)  # 2725

# Login protection (SRS 11.3)
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    app_env: str = "development"
    database_url: str = "postgresql+psycopg://ucas:change-me@127.0.0.1:5433/ucas"
    # Neon: DATABASE_URL is the pooled connection (app traffic); DATABASE_URL_UNPOOLED is the
    # direct one, needed for migrations (session-level operations do not work through PgBouncer).
    database_url_unpooled: str = ""
    secret_key: str = "dev-insecure-secret-change-me"
    access_token_minutes: int = 60
    cors_origins: str = "http://localhost:5173"
    # Folder with the built frontend. If it exists, the API also serves the website (single-service hosting).
    static_dir: str = "static"

    @field_validator("database_url", "database_url_unpooled")
    @classmethod
    def _use_psycopg_driver(cls, v: str) -> str:
        # Hosted providers (Neon, Render) give "postgres://" or "postgresql://" URLs; we use the psycopg 3 driver.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @property
    def migration_url(self) -> str:
        return self.database_url_unpooled or self.database_url

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


INSECURE_SECRETS = {"", "dev-insecure-secret-change-me", "change-me", "change-me-to-a-long-random-string"}


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.app_env == "production" and (s.secret_key in INSECURE_SECRETS or len(s.secret_key) < 32):
        raise RuntimeError("SECRET_KEY must be set to a random value of at least 32 characters in production.")
    return s
