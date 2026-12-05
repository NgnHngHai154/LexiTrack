from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(case_sensitive=False, env_file=None, extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://lexitrack:change-me@localhost:5432/lexitrack"
    test_database_url: str | None = None
    redis_url: str | None = "redis://localhost:6379/0"
    jwt_secret: str = "change-me-to-a-long-random-string"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = Field(default=15, ge=1, le=1440)
    refresh_token_days: int = Field(
        default=30, ge=1, le=365, validation_alias="REFRESH_TOKEN_EXPIRE_DAYS"
    )
    cors_origins: str = "http://localhost:3000"
    default_daily_goal: int = Field(default=5, ge=1, le=100)
    default_timezone: str = "Asia/Ho_Chi_Minh"
    dictionary_providers: str = "free_dictionary,mock"
    free_dictionary_base_url: str = "https://api.dictionaryapi.dev/api/v2/entries/en"
    dictionary_request_timeout_seconds: float = Field(default=8.0, gt=0, le=60)
    dictionary_max_retries: int = Field(default=3, ge=0, le=10)
    dictionary_cache_ttl_seconds: int = Field(default=2_592_000, ge=0)
    dictionary_negative_cache_ttl_seconds: int = Field(default=3600, ge=0)
    oxford_app_id: str | None = None
    oxford_app_key: str | None = None
    oxford_base_url: str = "https://od-api-sandbox.oxforddictionaries.com/api/v2"
    oxford_language: str = "en-gb"
    oxford_cache_ttl_seconds: int = Field(default=2_592_000, ge=0)
    google_translate_api_key: str | None = None
    google_translate_url: str = "https://translation.googleapis.com/language/translate/v2"
    translation_cache_ttl_seconds: int = Field(default=2_592_000, ge=0)
    sentry_dsn: str | None = None

    @property
    def dictionary_timeout_seconds(self) -> float:
        return self.dictionary_request_timeout_seconds

    @property
    def free_dictionary_enabled(self) -> bool:
        return "free_dictionary" in self._provider_names

    @property
    def mock_dictionary_enabled(self) -> bool:
        return "mock" in self._provider_names

    @property
    def _provider_names(self) -> set[str]:
        return {
            name.strip().lower() for name in self.dictionary_providers.split(",") if name.strip()
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
