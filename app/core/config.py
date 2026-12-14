
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Application
    app_name: str = "Health Check API"
    app_version: str = "1.0.0"
    app_description: str = "Backend приложения Чек-ап здоровья"

    environment: Literal["development", "production", "testing"] = "development"

    # Database
    database_url: str = Field(min_length=1)
    migration_database_url: str | None = None

    # JWT
    secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = Field(default=30, gt=0, le=1440)
    algorithm: str = "HS256"

    # CORS
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ]
    )

    # SMTP
    smtp_host: str | None = None
    smtp_port: int = Field(default=465, ge=1, le=65535)
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str | None = None
    smtp_from_name: str = "Чек-ап здоровья"
    smtp_ssl: bool = True
    smtp_starttls: bool = False

    # Email verification
    email_verification_expire_hours: int = Field(
        default=24,
        gt=0,
        le=168,
    )

    # Password reset
    password_reset_expire_minutes: int = Field(
        default=30,
        gt=0,
        le=1440,
    )

    # Application URL
    app_base_url: str = "http://localhost:8000"

    @model_validator(mode="after")
    def validate_settings(self):
        if self.smtp_ssl and self.smtp_starttls:
            raise ValueError(
                "SMTP_SSL и SMTP_STARTTLS нельзя включать одновременно"
            )

        if self.environment == "production" and "*" in self.cors_origins:
            raise ValueError(
                "В production нельзя использовать CORS_ORIGINS=*"
            )

        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
