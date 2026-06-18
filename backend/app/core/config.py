from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl, validator
from typing import List, Optional
import secrets


class Settings(BaseSettings):
    APP_NAME: str = "SimplifyedOps"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # Security
    SECRET_KEY: str = secrets.token_urlsafe(32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://simplifyedops:password@localhost:5432/simplifyedops"
    DATABASE_URL_SYNC: str = "postgresql://simplifyedops:password@localhost:5432/simplifyedops"
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_CELERY_URL: str = "redis://localhost:6379/1"

    # Celery
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # CORS
    BACKEND_CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:8000"]

    # Encryption key for cloud credentials (Fernet key, base64)
    CREDENTIAL_ENCRYPTION_KEY: str = ""

    # Sync intervals (seconds)
    SERVER_SYNC_INTERVAL: int = 300
    COST_SYNC_INTERVAL: int = 3600
    SCHEDULE_CHECK_INTERVAL: int = 60
    IDLE_CHECK_INTERVAL: int = 300

    # Idle shutdown defaults
    CPU_IDLE_THRESHOLD: float = 5.0       # percent
    NETWORK_IDLE_THRESHOLD: float = 1.0   # MB/s
    IDLE_DURATION_MINUTES: int = 60

    # Pagination
    DEFAULT_PAGE_SIZE: int = 50
    MAX_PAGE_SIZE: int = 200

    # Notifications
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: str = "noreply@simplifyedops.io"
    SLACK_WEBHOOK_URL: Optional[str] = None

    # Budget alert defaults
    DEFAULT_BUDGET_ALERT_THRESHOLD: float = 80.0  # percent

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
