from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    cache_ttl_quotes: int = 900       # 15 minutes
    cache_ttl_fundamentals: int = 14400  # 4 hours
    environment: str = "development"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
