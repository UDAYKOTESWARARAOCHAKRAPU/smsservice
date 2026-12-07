from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mongodb_url: str = "mongodb://localhost:27017"
    mongodb_db: str = "sms_test_inbox"
    jwt_secret: str = Field(min_length=32)
    jwt_expire_minutes: int = 60
    rate_limit_per_minute: int = 60
    message_retention_days: int = Field(default=7, ge=1)

    @field_validator("jwt_secret")
    @classmethod
    def _not_a_placeholder(cls, value: str) -> str:
        if "change-me" in value.lower():
            raise ValueError("JWT_SECRET is still the example placeholder. Set a random value.")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
