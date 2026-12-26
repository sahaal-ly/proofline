"""Settings come from environment variables only; nothing secret has a default."""

import re
from functools import lru_cache

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PROOFLINE_", hide_input_in_errors=True)

    # Must be a role without SUPERUSER or BYPASSRLS, or isolation policies are ignored.
    database_url: SecretStr
    # 32 random bytes as 64 hex characters. Without it, checkpoints cannot be signed.
    signing_key: SecretStr | None = None
    # Encrypts stored GitHub tokens. Same format.
    encryption_key: SecretStr | None = None
    # How often the worker collects each repository. 0 turns scheduling off.
    collect_interval_hours: int = 12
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

    @field_validator("signing_key", "encryption_key", mode="before")
    @classmethod
    def _hex_key(cls, value: object) -> object:
        if value == "":
            return None
        if isinstance(value, str) and not re.fullmatch(r"[0-9a-fA-F]{64}", value):
            raise ValueError("must be 64 hex characters")  # never include the value
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
