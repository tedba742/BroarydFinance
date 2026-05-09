"""
Nordic Macro Dashboard — Sweden + Norway specific economic indicators.

Sources:
  - FRED CSV: Sweden 10Y yield, Sweden real GDP, Sweden unemployment, Norway industrial production
  - SCB API (Statistics Sweden): CPIF inflation (POST endpoint, no API key)

Sweden's Riksbank targets CPIF (CPI with fixed interest rate) at 2%.
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}
FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="

# FRED series for Nordic macro
FRED_SERIES = {
    "se_10y": "IRLTLT01SEQ156N",       # Sweden 10Y gov bond yield (quarterly)
    "se_gdp": "CLVMNACSCAB1GQSE",      # Sweden real GDP (quarterly, index)
    "se_unemployment": "LRHUTTTTSEQ156S",  # Sweden unemployment rate (quarterly)
    "no_industrial": "NORPRODSTKDQPSMEI",  # Norway industrial production (quarterly)
}

# SCB API for CPIF (Swedish target inflation)
SCB_CPIF_URL = "https://api.scb.se/OV0104/v1/doris/en/ssd/PR/PR0101/PR0101A/KPIFastM2"
SCB_CPIF_BODY = {
    "query": [
        {
            "code": "ContentsCode",
            "selection": {"filter": "item", "values": ["000004VU"]},
        }
    ],
    "response": {"format": "json"},
}


def _parse_fred_csv(text: str) -> list[tuple[str, float]]:
    """Parse FRED CSV into list of (date, value) tuples."""
    rows = []
    for line in text.strip().split("\n")[1:]:
        parts = line.split(",")
        if len(parts) == 2 and parts[1].strip() not in (".", ""):
            try:
                rows.append((parts[0].strip(), float(parts[1].strip())))
            except ValueError:
                continue
    return rows


def _yoy_quarterly(rows: list[tuple[str, float]]) -> float | None:
    """Year-over-year change for quarterly data (4 quarters back)."""
    if len(rows) > 4 and rows[-4][1]:
        return round((rows[-1][1] - rows[-4][1]) / abs(rows[-4][1]) * 100, 1)
    return None


def _qoq(rows: list[tuple[str, float]]) -> float | None:
    """Quarter-over-quarter change."""
    if len(rows) >= 2 and rows[-2][1]:
        return round((rows[-1][1] - rows[-2][1]) / abs(rows[-2][1]) * 100, 1)
    return None


async def _fetch_fred(series: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    """Fetch a single FRED CSV series."""
    try:
        r = await client.get(f"{FRED_BASE}{series}", timeout=15.0)
        if r.status_code != 200:
            return []
        return _parse_fred_csv(r.text)
    except Exception:
        return []


def _parse_scb_cpif(data: dict) -> list[tuple[str, float]]:
    """Parse SCB JSON response into (date, value) tuples.

    SCB returns: {"columns": [...], "data": [{"key": ["2024M01"], "values": ["1.5"]}, ...]}
    """
    rows = []
    try:
        for entry in data.get("data", []):
            key = entry["key"][0]  # e.g. "2024M01"
            val_str = entry["values"][0]
            if val_str in (".", "..", ""):
                continue
            # Convert "2024M01" → "2024-01-01"
            year, month = key.split("M")
            date_str = f"{year}-{month.zfill(2)}-01"
            rows.append((date_str, float(val_str)))
    except Exception:
        pass
    return rows


async def _fetch_scb_cpif(client: httpx.AsyncClient) -> list[tuple[str, float]]:
    """Fetch CPIF data from SCB API via POST."""
    try:
        r = await client.post(
            SCB_CPIF_URL,
            json=SCB_CPIF_BODY,
            timeout=15.0,
        )
        if r.status_code != 200:
            return []
        return _parse_scb_cpif(r.json())
    except Exception:
        return []


def _signal_cpif(value: float | None) -> str:
    """Signal for CPIF relative to Riksbank's 2% target."""
    if value is None:
        return "UNKNOWN"
    if value > 4.0:
        return "HOT"
    if value > 2.5:
        return "ABOVE_TARGET"
    if value >= 1.5:
        return "ON_TARGET"
    if value >= 0.5:
        return "BELOW_TARGET"
    return "DEFLATIONARY"


def _signal_unemployment(value: float | None) -> str:
    """Signal for Swedish unemployment rate."""
    if value is None:
        return "UNKNOWN"
    if value < 6.0:
        return "TIGHT"
    if value < 7.5:
        return "NORMAL"
    if value < 9.0:
        return "ELEVATED"
    return "HIGH"


def _signal_gdp(yoy: float | None) -> str:
    """Signal for Swedish GDP growth."""
    if yoy is None:
        return "UNKNOWN"
    if yoy > 3.0:
        return "STRONG"
    if yoy > 1.0:
        return "MODERATE"
    if yoy > 0:
        return "SLOW"
    if yoy > -1.0:
        return "STAGNANT"
    return "CONTRACTION"


def _signal_industrial(yoy: float | None) -> str:
    """Signal for Norway industrial production."""
    if yoy is None:
        return "UNKNOWN"
    if yoy > 5.0:
        return "EXPANSION"
    if yoy > 0:
        return "GROWING"
    if yoy > -5.0:
        return "SLOWING"
    return "CONTRACTION"


def _determine_outlook(
    cpif_signal: str,
    unemp_signal: str,
    gdp_signal: str,
    industrial_signal: str,
) -> str:
    """Determine overall Nordic economic outlook from individual signals."""
    positive = {"TIGHT", "STRONG", "MODERATE", "EXPANSION", "GROWING", "ON_TARGET"}
    negative = {"HIGH", "CONTRACTION", "HOT", "DEFLATIONARY"}

    signals = [cpif_signal, unemp_signal, gdp_signal, industrial_signal]
    pos_count = sum(1 for s in signals if s in positive)
    neg_count = sum(1 for s in signals if s in negative)

    if pos_count >= 3 and neg_count == 0:
        return "EXPANSION"
    if pos_count >= 2:
        return "STABLE"
    if neg_count >= 2:
        return "CONTRACTION"
    return "SLOWING"


async def get_nordic_macro() -> dict:
    """Fetch Sweden + Norway macro indicators and compute Nordic outlook."""
    if "nordic" in _cache:
        return _cache["nordic"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        try:
            se_10y_rows, se_gdp_rows, se_unemp_rows, no_ind_rows, cpif_rows = (
                await asyncio.gather(
                    _fetch_fred(FRED_SERIES["se_10y"], c),
                    _fetch_fred(FRED_SERIES["se_gdp"], c),
                    _fetch_fred(FRED_SERIES["se_unemployment"], c),
                    _fetch_fred(FRED_SERIES["no_industrial"], c),
                    _fetch_scb_cpif(c),
                )
            )
        except Exception:
            return {"error": "Could not fetch Nordic macro data."}

    # --- Sweden CPIF ---
    cpif_val = cpif_rows[-1][1] if cpif_rows else None
    cpif_yoy = cpif_val  # CPIF is already a YoY % change
    cpif_signal = _signal_cpif(cpif_val)

    # --- Sweden unemployment ---
    unemp_val = se_unemp_rows[-1][1] if se_unemp_rows else None
    unemp_signal = _signal_unemployment(unemp_val)

    # --- Sweden GDP ---
    gdp_val = se_gdp_rows[-1][1] if se_gdp_rows else None
    gdp_yoy = _yoy_quarterly(se_gdp_rows)
    gdp_signal = _signal_gdp(gdp_yoy)

    # --- Sweden 10Y yield ---
    se_10y_val = se_10y_rows[-1][1] if se_10y_rows else None

    # --- Norway industrial production ---
    no_ind_val = no_ind_rows[-1][1] if no_ind_rows else None
    no_ind_yoy = _yoy_quarterly(no_ind_rows)
    no_ind_signal = _signal_industrial(no_ind_yoy)

    # --- Nordic outlook ---
    outlook = _determine_outlook(cpif_signal, unemp_signal, gdp_signal, no_ind_signal)

    # Build description
    parts = []
    if cpif_val is not None:
        parts.append(f"CPIF at {cpif_val:.1f}% (target 2%)")
    if unemp_val is not None:
        parts.append(f"unemployment {unemp_val:.1f}%")
    if gdp_yoy is not None:
        parts.append(f"GDP growth {gdp_yoy:+.1f}% YoY")
    desc = f"Sweden: {', '.join(parts)}." if parts else "Limited data available."
    if no_ind_yoy is not None:
        desc += f" Norway industrial production {no_ind_yoy:+.1f}% YoY."

    result = {
        "sweden": {
            "cpif": {
                "value": cpif_val,
                "yoy_pct": cpif_yoy,
                "signal": cpif_signal,
                "description": "CPIF (CPI with fixed interest rate). Riksbank target: 2%.",
                "history": [{"date": d, "value": v} for d, v in cpif_rows[-60:]],
            },
            "unemployment": {
                "value": unemp_val,
                "signal": unemp_signal,
                "description": "Harmonised unemployment rate, quarterly.",
                "history": [{"date": d, "value": v} for d, v in se_unemp_rows[-40:]],
            },
            "gdp_growth": {
                "value": gdp_yoy,
                "yoy_pct": gdp_yoy,
                "signal": gdp_signal,
                "description": f"Real GDP YoY growth: {gdp_yoy}%." if gdp_yoy is not None else "Real GDP growth.",
                "history": [{"date": d, "value": v} for d, v in se_gdp_rows[-40:]],
            },
            "policy_rate": {
                "value": round(se_10y_val, 2) if se_10y_val is not None else None,
                "signal": (
                    "HIGH" if se_10y_val and se_10y_val > 3.5
                    else "ELEVATED" if se_10y_val and se_10y_val > 2.5
                    else "MODERATE" if se_10y_val and se_10y_val > 1.5
                    else "LOW" if se_10y_val is not None
                    else "UNKNOWN"
                ),
                "description": "10Y government bond yield (proxy for monetary conditions).",
                "history": [{"date": d, "value": round(v, 2)} for d, v in se_10y_rows[-40:]] if se_10y_rows else [],
            },
        },
        "norway": {
            "industrial_production": {
                "value": no_ind_val,
                "yoy_pct": no_ind_yoy,
                "signal": no_ind_signal,
                "description": "Industrial production index, quarterly.",
                "history": [{"date": d, "value": v} for d, v in no_ind_rows[-40:]],
            },
        },
        "nordic_outlook": outlook,
        "description": desc,
    }
    _cache["nordic"] = result
    return result
