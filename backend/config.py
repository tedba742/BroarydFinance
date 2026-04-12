from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    cache_ttl_quotes: int = 900       # 15 minutes
    cache_ttl_fundamentals: int = 14400  # 4 hours
    environment: str = "development"
    ollama_model: str = "gemma3:12b-it-qat"   # e.g. qwen2.5:14b, gemma2:27b

    # Economic Profit (Mauboussin) framework
    # EP rate = ROIC - WACC. Without beta/debt data we use a single proxy WACC
    # across the whole universe. 8% is Mauboussin's typical non-financial
    # large-cap number and roughly the median observed WACC in US/EU.
    default_wacc_pct: float = 8.0
    # Minimum ROIC - WACC spread (percentage points) to count as a "value creator"
    ep_quadrant_spread_threshold: float = 5.0
    # Minimum 3Y earnings growth rate (%) to count as "growing"
    ep_quadrant_growth_threshold: float = 5.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
