import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import SecretStr, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Glitter DevHub"
    app_version: str = "1.0.0"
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

    db_pool_size: int = Field(default=5, ge=1, le=100)
    db_max_overflow: int = Field(default=10, ge=0, le=100)
    db_pool_timeout: int = Field(default=30, ge=1, le=120)
    db_pool_recycle: int = Field(default=1800, ge=60, le=86400)
    db_pool_pre_ping: bool = True
    db_echo: bool = False
    db_connect_timeout: int = Field(default=10, ge=1, le=60)
    request_body_max_bytes: int = Field(default=2 * 1024 * 1024, ge=256 * 1024, le=16 * 1024 * 1024)
    session_activity_interval_seconds: int = Field(default=300, ge=60, le=3600)
    security_metrics_enabled: bool = True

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
    maintenance_retry_seconds: int = Field(default=300, ge=60, le=86400)
    production_enabled: bool = False
    production_policy_sha256: str = ""
    service_notice_file: str = ""
    privacy_requests_enabled: bool = False
    privacy_request_retention_days: int = Field(default=0, ge=0, le=3650)
    public_beta_enabled: bool = False
    beta_policy_file: str = ""
    beta_feedback_enabled: bool = True
    registration_enabled: bool = False
    policies_ready: bool = False
    terms_version: str = ""
    privacy_version: str = ""
    session_cookie_name: str = "devhub_session"
    session_ttl_seconds: int = Field(default=86400, ge=300, le=2592000)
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
    moderation_enabled: bool = False
    collaboration_enabled: bool = False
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

    @property
    def service_policies_enabled(self) -> bool:
        return self.public_beta_enabled or self.production_enabled

    @model_validator(mode="after")
    def validate_environment(self) -> "Settings":
        if not self.secret_key.get_secret_value().strip():
            raise ValueError("SECRET_KEY is required")

        if not self.database_url.get_secret_value().strip():
            raise ValueError("DATABASE_URL is required")

        if self.app_env not in {"development", "production"}:
            raise ValueError("APP_ENV must be development or production")
        if self.app_env == "production":
            if not self.security_headers_enabled or not self.csp_enabled:
                raise ValueError("Production security headers and CSP must be enabled")
            if self.db_echo:
                raise ValueError("Production DB_ECHO must be false")
            if self.app_debug:
                raise ValueError("APP_DEBUG must be false in production")
            if len(self.secret_key.get_secret_value()) < 32 or self.secret_key.get_secret_value() in {"REPLACE_WITH_RANDOM_SECRET", "change-me"}:
                raise ValueError("Production SECRET_KEY must be a strong random value")
            base = urlsplit(self.base_url)
            if base.scheme != "https" or not base.hostname or base.username or base.password or base.query or base.fragment or base.path not in ("", "/"):
                raise ValueError("Production BASE_URL must be a public HTTPS origin")
            if self.smtp_username and not self.smtp_starttls:
                raise ValueError("Production SMTP authentication requires STARTTLS")
            if self.registration_enabled and self.auth_email_verification_required and not (self.smtp_host and self.smtp_from_address):
                raise ValueError("SMTP must be configured when verified registration is enabled")
        if self.production_enabled:
            if self.app_env != "production" or self.app_host not in ("127.0.0.1", "::1"):
                raise ValueError("Production launch requires production environment and loopback binding")
            if self.cors_enabled or self.api_docs_enabled or self.api_redoc_enabled or self.api_openapi_enabled:
                raise ValueError("Production launch requires disabled CORS and interactive API documentation")
            if not self.db_pool_pre_ping or not self.allowed_hosts or any("*" in host for host in self.allowed_hosts) or urlsplit(self.base_url).hostname not in self.allowed_hosts:
                raise ValueError("Production launch requires explicit allowed hosts and database pre-ping")
            if not re.fullmatch(r"[0-9a-f]{64}", self.production_policy_sha256):
                raise ValueError("Production launch requires an approved policy SHA-256 fingerprint")
            if not self.policies_ready or not self.auth_email_verification_required or not self.smtp_host or not self.smtp_from_address or not self.smtp_starttls:
                raise ValueError("Production launch requires approved policies and verified email configuration")
        if self.app_locale not in self.app_supported_locales:
            raise ValueError("APP_LOCALE must be supported")
        if self.directory_page_size > self.directory_max_page_size:
            raise ValueError("DIRECTORY_PAGE_SIZE must not exceed DIRECTORY_MAX_PAGE_SIZE")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
