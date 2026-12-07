from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db: str = "sms_test_inbox"
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = 60
    rate_limit_per_minute: int = 60
    message_retention_days: int = 7


@lru_cache
def get_settings() -> Settings:
    return Settings()
