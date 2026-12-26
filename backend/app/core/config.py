"""Settings come from environment variables only; nothing secret has a default."""

from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PROOFLINE_")

    # Must be a role without SUPERUSER or BYPASSRLS, or isolation policies are ignored.
    database_url: SecretStr
    enable_docs: bool = False
    # Turn off only for plain-HTTP local use.
    cookie_secure: bool = True
    allow_registration: bool = True
    session_lifetime_minutes: int = 720
    session_idle_minutes: int = 60
    login_window_minutes: int = 15
    login_max_per_email_ip: int = 5
    login_max_per_email: int = 50
    login_max_per_ip: int = 30


@lru_cache
def get_settings() -> Settings:
    return Settings()
