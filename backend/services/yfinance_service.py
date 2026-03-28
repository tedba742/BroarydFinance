"""
yfinance_service.py — replaced by stooq_service.py
This module now just re-exports from stooq_service for backward compatibility.
"""
from services.stooq_service import (
    get_all_indices,
    get_current_quote,
    get_price_history,
    INDEX_CONFIG,
    COUNTRY_TO_BOND_KEY,
)

__all__ = [
    "get_all_indices",
    "get_current_quote",
    "get_price_history",
    "INDEX_CONFIG",
    "COUNTRY_TO_BOND_KEY",
]
