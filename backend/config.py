from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    cache_ttl_quotes: int = 900       # 15 minutes
    cache_ttl_fundamentals: int = 14400  # 4 hours
    environment: str = "development"
    ollama_model: str = "gemma3:12b-it-qat"   # e.g. qwen2.5:14b, gemma2:27b

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
