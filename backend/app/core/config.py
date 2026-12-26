"""Settings come from environment variables only; nothing secret has a default."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PROOFLINE_")

    database_url: SecretStr
    enable_docs: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
