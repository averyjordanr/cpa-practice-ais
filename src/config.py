"""Application configuration."""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Database
    database_url: str = "postgresql://cpa_user:cpa_password@localhost:5432/cpa_ais"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o"

    # Application
    app_name: str = "CPA Practice AIS"
    debug: bool = False

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
