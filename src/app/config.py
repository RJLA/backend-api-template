from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Backend API Template"
    debug: bool = False
    log_level: str = "INFO"

    # Database
    database_url: str
    db_min_size: int = 2
    db_max_size: int = 10

    # JWT — min_length makes a weak/placeholder secret fail at startup, not in production.
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    # Rate limiting (per-IP, applied to auth endpoints)
    rate_limit_enabled: bool = True
    auth_rate_limit: str = "10/minute"


# Required fields (database_url, jwt_secret_key) come from the environment.
settings = Settings()  # type: ignore[call-arg]
