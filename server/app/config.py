from functools import lru_cache
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Database
    database_url: str = "postgresql://sbm:sbm@localhost:5432/sbm"

    # Redis / Celery
    redis_url: str = "redis://localhost:6379/0"

    # JWT
    secret_key: str = "dev-secret-key-change-in-production"
    access_token_expire_minutes: int = 10080  # 7 days

    # S3 / MinIO
    s3_endpoint_url: Optional[str] = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "sbm-leads"
    s3_region: str = "us-east-1"
    use_local_storage: bool = False

    # Google APIs
    google_cloud_vision_credentials_json: Optional[str] = None
    google_maps_api_key: Optional[str] = None

    # SerpAPI
    serpapi_key: Optional[str] = None

    # Twilio
    twilio_account_sid: Optional[str] = None
    twilio_auth_token: Optional[str] = None
    twilio_from_number: Optional[str] = None

    # SendGrid
    sendgrid_api_key: Optional[str] = None
    enable_email: bool = False

    # Agency info
    agency_name: str = "SBM Agency"
    agency_url: str = "https://sbmagency.com"
    agency_phone: Optional[str] = None

    # Rate limits
    global_daily_sms_limit: int = 200
    user_daily_sms_limit: int = 50

    # Internal passcode (for single-user MVP)
    internal_passcode: str = "changeme123"

    @property
    def is_email_enabled(self) -> bool:
        return self.enable_email and bool(self.sendgrid_api_key)


@lru_cache()
def get_settings() -> Settings:
    return Settings()
