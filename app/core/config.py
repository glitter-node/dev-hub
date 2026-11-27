from functools import lru_cache
from typing import Any

from pydantic import SecretStr, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Glitter DevHub"
    app_version: str = "0.1.0"
    app_env: str = "production"
    app_debug: bool = False
    app_host: str = "127.0.0.1"
    app_port: int = 8008
    base_url: str = "https://dev-hub.glitter.kr"

    secret_key: SecretStr
    database_url: SecretStr

    app_locale: str = "ko"
    app_fallback_locale: str = "en"
    app_supported_locales: list[str] = Field(
        default_factory=lambda: ["ko", "en", "ja", "zh-CN"]
    )
    app_timezone: str = "Asia/Seoul"

    allowed_hosts: list[str] = Field(
        default_factory=lambda: ["dev-hub.glitter.kr"]
    )

    cors_enabled: bool = False
    cors_allowed_origins: list[str] = Field(
        default_factory=lambda: ["https://dev-hub.glitter.kr"]
    )

    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800
    db_pool_pre_ping: bool = True
    db_echo: bool = False

    security_headers_enabled: bool = True
    csp_enabled: bool = True

    hsts_enabled: bool = True
    hsts_max_age: int = 31536000
    hsts_include_subdomains: bool = False
    hsts_preload: bool = False

    api_enabled: bool = True
    api_docs_enabled: bool = False
    api_redoc_enabled: bool = False
    api_openapi_enabled: bool = False
    api_docs_access: str = "admin"

    maintenance_mode: bool = False
    registration_enabled: bool = False
    policies_ready: bool = False
    terms_version: str = ""
    privacy_version: str = ""
    session_cookie_name: str = "devhub_session"
    session_ttl_seconds: int = 86400
    auth_email_verification_required: bool = True
    auth_verification_ttl_seconds: int = 3600
    auth_password_reset_ttl_seconds: int = 1800
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_starttls: bool = True
    smtp_from_address: str = ""
    smtp_from_name: str = "Glitter DevHub"

    log_level: str = "INFO"

    def __init__(self, **data: Any) -> None:
        super().__init__(**data)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
