from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "payments-service"
    app_env: str = "dev"
    api_key: str = Field(..., alias="API_KEY")
    database_url: str = Field(..., alias="DATABASE_URL")
    rabbit_url: str = Field(..., alias="RABBIT_URL")
    outbox_publish_interval_seconds: int = Field(2, alias="OUTBOX_PUBLISH_INTERVAL_SECONDS")
    webhook_timeout_seconds: int = Field(5, alias="WEBHOOK_TIMEOUT_SECONDS")


@lru_cache
def get_settings() -> Settings:
    return Settings()
