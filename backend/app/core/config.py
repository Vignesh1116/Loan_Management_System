from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    APP_NAME: str = "Loan Management System"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_PREFIX: str = "/api"

    SECRET_KEY: str = "dev-only-secret-key-change-in-production-32chars-min"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    DATABASE_URL: str = "sqlite:///./loan_management_dev.db"

    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173"

    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 120
    AUTH_RATE_LIMIT_PER_MINUTE: int = 20

    DEFAULT_FIXED_FINE: Decimal = Decimal("100.00")
    CURRENCY_CODE: str = "INR"
    CURRENCY_SYMBOL: str = "₹"

    INITIAL_ADMIN_USERNAME: str = "admin"
    INITIAL_ADMIN_PASSWORD: str = "Admin@ChangeMe123!"
    INITIAL_ADMIN_EMAIL: str = "admin@loanmanagement.local"

    WHATSAPP_CLOUD_API_URL: str = "https://graph.facebook.com/v21.0"
    WHATSAPP_CLOUD_API_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""
    WHATSAPP_DEFAULT_COUNTRY_CODE: str = "91"

    STATEMENTS_DIR: str = "./storage/statements"

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            return url.replace("postgres://", "postgresql+psycopg2://", 1)
        if url.startswith("postgresql://") and "+psycopg2" not in url:
            return url.replace("postgresql://", "postgresql+psycopg2://", 1)
        return url

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def statements_path(self) -> Path:
        path = Path(self.STATEMENTS_DIR)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def whatsapp_cloud_configured(self) -> bool:
        return bool(self.WHATSAPP_CLOUD_API_TOKEN and self.WHATSAPP_PHONE_NUMBER_ID)


@lru_cache
def get_settings() -> Settings:
    return Settings()
