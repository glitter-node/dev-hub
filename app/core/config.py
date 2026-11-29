from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Glitter DevHub"
    app_version: str = "0.5.0"
    app_env: str = "production"
    app_debug: bool = False
    app_host: str = "127.0.0.1"
    app_port: int = 8008
    base_url: str = "https://dev-hub.glitter.kr"

    secret_key: SecretStr = SecretStr("")
    database_url: SecretStr = SecretStr("")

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
    media_storage_dir: Path = Path("var/media")
    release_storage_dir: Path = Path("var/releases")
    release_upload_enabled: bool = False
    release_download_enabled: bool = True
    release_asset_max_bytes: int = Field(default=25 * 1024 * 1024, ge=1)
    release_max_assets: int = Field(default=10, ge=1, le=100)
    release_max_total_bytes: int = Field(default=100 * 1024 * 1024, ge=1)
    release_allowed_extensions: list[str] = Field(default_factory=lambda: [".zip", ".tar.gz", ".tgz", ".pdf", ".txt"])
    release_allowed_media_types: list[str] = Field(default_factory=lambda: ["application/zip", "application/gzip", "application/pdf", "text/plain"])
    communication_enabled: bool = False
    discussions_enabled: bool = True
    project_comments_enabled: bool = True
    release_comments_enabled: bool = True
    direct_messages_enabled: bool = True
    notifications_enabled: bool = True
    content_reporting_enabled: bool = True
    notification_poll_interval_seconds: int = Field(default=30, ge=5, le=300)
    message_poll_interval_seconds: int = Field(default=10, ge=5, le=300)
    discussion_title_max_length: int = Field(default=150, ge=1, le=150)
    discussion_body_max_length: int = Field(default=20000, ge=1, le=20000)
    comment_max_length: int = Field(default=5000, ge=1, le=5000)
    direct_message_max_length: int = Field(default=5000, ge=1, le=5000)
    report_description_max_length: int = Field(default=2000, ge=1, le=2000)
    media_avatar_max_bytes: int = Field(default=5 * 1024 * 1024, ge=1, le=50 * 1024 * 1024)
    media_cover_max_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=50 * 1024 * 1024)
    media_gallery_max_bytes: int = Field(default=10 * 1024 * 1024, ge=1, le=50 * 1024 * 1024)
    media_max_pixels: int = Field(default=25_000_000, ge=1, le=25_000_000)
    media_gallery_max_count: int = Field(default=10, ge=1, le=100)
    media_user_max_bytes: int = Field(default=100 * 1024 * 1024, ge=1, le=10 * 1024 * 1024 * 1024)
    media_webp_quality: int = Field(default=82, ge=1, le=100)
    directory_page_size: int = Field(default=20, ge=1, le=100)
    directory_max_page_size: int = Field(default=100, ge=1, le=100)

    @model_validator(mode="after")
    def validate_environment(self) -> "Settings":
        if not self.secret_key.get_secret_value().strip():
            raise ValueError("SECRET_KEY is required")

        if not self.database_url.get_secret_value().strip():
            raise ValueError("DATABASE_URL is required")

        if self.app_env not in {"development", "production"}:
            raise ValueError("APP_ENV must be development or production")
        if self.app_env == "production":
            if self.app_debug:
                raise ValueError("APP_DEBUG must be false in production")
            if len(self.secret_key.get_secret_value()) < 32 or self.secret_key.get_secret_value() in {"REPLACE_WITH_RANDOM_SECRET", "change-me"}:
                raise ValueError("Production SECRET_KEY must be a strong random value")
            if not self.base_url.startswith("https://"):
                raise ValueError("Production BASE_URL must use HTTPS")
            if self.registration_enabled and self.auth_email_verification_required and not (self.smtp_host and self.smtp_from_address):
                raise ValueError("SMTP must be configured when verified registration is enabled")
        if self.app_locale not in self.app_supported_locales:
            raise ValueError("APP_LOCALE must be supported")
        if self.directory_page_size > self.directory_max_page_size:
            raise ValueError("DIRECTORY_PAGE_SIZE must not exceed DIRECTORY_MAX_PAGE_SIZE")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
