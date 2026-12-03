from datetime import time
from functools import lru_cache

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

    database_url: str = "postgresql+psycopg://ucas:change-me@localhost:5433/ucas"
    secret_key: str = "dev-insecure-secret-change-me"
    access_token_minutes: int = 60
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
