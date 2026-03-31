"""
Macro Regime Indicator — VIX + Credit Spreads + Yield Curve.

Combines three signals into an overall risk regime:
  - VIX (fear gauge): Yahoo Finance ^VIX
  - HY Credit Spread (credit risk): FRED BAMLH0A0HYM2
  - Yield Curve (recession signal): existing 2Y/10Y spread from Riksbank
"""
import httpx
from cachetools import TTLCache

from config import settings
from services.riksbank_service import get_current_yield
from services.yahoo_limiter import HEADERS as YAHOO_HEADERS

_vix_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_quotes)
_hy_cache: TTLCache = TTLCache(maxsize=4, ttl=43200)  # 12 hours


async def _fetch_vix() -> dict:
    """Fetch VIX current level and 1M history."""
    if "vix" in _vix_cache:
        return _vix_cache["vix"]

    url = "https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX?range=1mo&interval=1d"
    try:
        async with httpx.AsyncClient(headers=YAHOO_HEADERS, timeout=10.0) as c:
            r = await c.get(url)
            if r.status_code != 200:
                return {}
            data = r.json()
            result = data["chart"]["result"][0]
            level = result["meta"]["regularMarketPrice"]
            closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
            closes = [x for x in closes if x is not None]
            out = {"level": round(level, 2), "closes": closes}
            _vix_cache["vix"] = out
            return out
    except Exception:
        return {}


async def _fetch_hy_spread() -> float | None:
    """Fetch ICE BofA HY credit spread from FRED CSV."""
    if "hy" in _hy_cache:
        return _hy_cache["hy"]

    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2"
    try:
        async with httpx.AsyncClient(headers=YAHOO_HEADERS, timeout=15.0) as c:
            r = await c.get(url)
            if r.status_code != 200 or "observation_date" not in r.text[:100]:
                return None
            lines = r.text.strip().split("\n")
            for line in reversed(lines):
                parts = line.split(",")
                if len(parts) == 2 and parts[1].strip() not in (".", ""):
                    try:
                        val = float(parts[1])
                        _hy_cache["hy"] = val
                        return val
                    except ValueError:
                        continue
    except Exception:
        pass
    return None


async def get_regime() -> dict:
    """Calculate macro regime from VIX + credit spread + yield curve."""
    vix_data = await _fetch_vix()
    hy_spread = await _fetch_hy_spread()

    # Get US 2Y and 10Y yields for spread calculation
    us_2y = await get_current_yield("US_10Y")  # We don't have 2Y from Riksbank
    us_10y = await get_current_yield("US_10Y")

    # Use Treasury 2Y if available
    from services.fred_service import get_current_yield as treasury_yield
    treasury_2y = await treasury_yield("US_2Y")
    treasury_10y = await treasury_yield("US_10Y")

    if treasury_2y is not None and treasury_10y is not None:
        yield_spread = round(treasury_10y - treasury_2y, 3)
    else:
        yield_spread = None

    vix = vix_data.get("level")
    vix_closes = vix_data.get("closes", [])

    # Determine individual signals
    vix_signal = "UNKNOWN"
    if vix is not None:
        if vix > 30:
            vix_signal = "FEAR"
        elif vix > 20:
            vix_signal = "ELEVATED"
        else:
            vix_signal = "CALM"

    hy_signal = "UNKNOWN"
    if hy_spread is not None:
        if hy_spread > 5.0:
            hy_signal = "STRESS"
        elif hy_spread > 4.0:
            hy_signal = "ELEVATED"
        else:
            hy_signal = "NORMAL"

    curve_signal = "UNKNOWN"
    if yield_spread is not None:
        if yield_spread < 0:
            curve_signal = "INVERTED"
        elif yield_spread < 0.3:
            curve_signal = "FLAT"
        else:
            curve_signal = "NORMAL"

    # Overall regime
    signals = [vix_signal, hy_signal, curve_signal]
    if "FEAR" in signals or "STRESS" in signals or "INVERTED" in signals:
        regime = "RISK_OFF"
        regime_desc = "Multiple stress signals active. Defensive positioning recommended."
    elif "ELEVATED" in signals:
        regime = "CAUTION"
        regime_desc = "Some indicators elevated. Monitor closely."
    elif all(s in ("CALM", "NORMAL") for s in signals):
        regime = "RISK_ON"
        regime_desc = "All clear. Macro conditions supportive for risk assets."
    else:
        regime = "MIXED"
        regime_desc = "Incomplete data. Check individual signals."

    return {
        "regime": regime,
        "regime_description": regime_desc,
        "vix": vix,
        "vix_signal": vix_signal,
        "vix_history": [round(x, 2) for x in vix_closes[-20:]] if vix_closes else [],
        "hy_spread": round(hy_spread, 2) if hy_spread is not None else None,
        "hy_signal": hy_signal,
        "yield_spread": yield_spread,
        "yield_spread_signal": curve_signal,
        "us_2y": treasury_2y,
        "us_10y": treasury_10y,
    }
