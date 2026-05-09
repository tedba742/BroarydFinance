from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    environment: str = "development"
    ollama_model: str = "gemma3:12b-it-qat"

    # ---- Cache TTLs (seconds) ----
    cache_ttl_intraday: int = 900           # 15 min — real-time signals (VIX, regime, market temp)
    cache_ttl_quotes: int = 900             # 15 min — intraday quotes
    cache_ttl_fundamentals: int = 14400     # 4 h — bond yields, EDGAR, most economic series
    cache_ttl_quarterly: int = 43200        # 12 h — quarterly FRED data, HY spread, margin debt
    cache_ttl_daily: int = 86400            # 24 h — slow-moving series, CIK lookups

    # ---- HTTP timeouts (seconds) ----
    http_timeout_fast: float = 10.0         # Yahoo real-time, indices
    http_timeout_default: float = 15.0      # FRED, ECB, EDGAR list, most APIs
    http_timeout_slow: float = 30.0         # EDGAR filing text, large CSVs

    # ---- HTTP retry policy ----
    http_max_retries: int = 3
    http_retry_base_backoff: float = 1.0    # exponential: 1s, 2s, 4s

    # ---- Economic Profit (Mauboussin) framework ----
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
