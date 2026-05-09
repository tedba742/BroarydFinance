"""
European Economic Sentiment — OECD CLI + ZEW Expectations.

Combines two sources for a panoramic view of European (and US) economic momentum:
  - OECD Composite Leading Indicators (CLI): amplitude-adjusted, 100 = trend
    Countries: US, DE, FR, SE, FI, DK, NO, UK, Euro Area
  - ZEW Eurozone Expectations (FRED series ZABOROEZM086SBDE): survey balance

CLI thresholds:
  > 101  = EXPANDING
  100-101 = STABLE
  99-100  = SLOWING
  < 99   = CONTRACTING

Aggregate signal derived from cross-country CLI consensus.
"""
import asyncio
import csv
import io
import logging

import httpx
from cachetools import TTLCache

from config import settings

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}

# OECD country codes → our short labels
# Note: Nordics (SWE, FIN, DNK, NOR) don't have OECD CLI data.
# G7 serves as a global bellwether. JPN, CAN, ITA, ESP round out coverage.
OECD_COUNTRIES = {
    "USA": "US",
    "DEU": "DE",
    "FRA": "FR",
    "GBR": "UK",
    "JPN": "JP",
    "CAN": "CA",
    "ITA": "IT",
    "ESP": "ES",
    "G7": "G7",
}

OECD_CLI_URL = (
    "https://sdmx.oecd.org/public/rest/data/"
    "OECD.SDD.STES,DSD_STES@DF_CLI,/"
    "USA+DEU+FRA+GBR+JPN+CAN+ITA+ESP+G7"
    ".M.LI.IX._Z.AA.IX._Z.H"
    "?format=csvfilewithlabels&lastNObservations=60"
)

FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
ZEW_SERIES = "ZABOROEZM086SBDE"


def _parse_fred_csv(text: str) -> list[tuple[str, float]]:
    """Parse a simple FRED two-column CSV (date, value)."""
    rows = []
    for line in text.strip().split("\n")[1:]:
        parts = line.split(",")
        if len(parts) == 2 and parts[1].strip() not in (".", ""):
            try:
                rows.append((parts[0].strip(), float(parts[1].strip())))
            except ValueError:
                continue
    return rows


def _cli_trend(value: float) -> str:
    """Classify CLI value into a trend label."""
    if value > 101:
        return "EXPANDING"
    elif value >= 100:
        return "STABLE"
    elif value >= 99:
        return "SLOWING"
    else:
        return "CONTRACTING"


def _zew_signal(value: float) -> str:
    """Classify ZEW expectations index."""
    if value > 30:
        return "STRONGLY_OPTIMISTIC"
    elif value > 10:
        return "OPTIMISTIC"
    elif value > -10:
        return "NEUTRAL"
    elif value > -30:
        return "PESSIMISTIC"
    else:
        return "STRONGLY_PESSIMISTIC"


def _aggregate_signal(indicators: dict) -> str:
    """Derive aggregate signal from the distribution of country CLI trends."""
    trends = [v.get("trend") for v in indicators.values() if v.get("trend")]
    if not trends:
        return "UNKNOWN"

    n = len(trends)
    expanding = trends.count("EXPANDING") + trends.count("STABLE")
    contracting = trends.count("CONTRACTING") + trends.count("SLOWING")

    if expanding >= n * 0.75:
        return "SYNCHRONIZED_EXPANSION"
    elif contracting >= n * 0.75:
        if any(t == "CONTRACTING" for t in trends):
            return "SYNCHRONIZED_CONTRACTION"
        return "SYNCHRONIZED_SLOWING"
    else:
        return "DIVERGING"


def _aggregate_description(signal: str) -> str:
    descs = {
        "SYNCHRONIZED_EXPANSION": (
            "Broad-based economic expansion across major economies. "
            "Leading indicators point to continued growth momentum."
        ),
        "SYNCHRONIZED_SLOWING": (
            "Most economies showing deceleration. Leading indicators "
            "suggest growth is losing momentum across regions."
        ),
        "SYNCHRONIZED_CONTRACTION": (
            "Widespread contraction signals. Leading indicators point to "
            "recessionary conditions across multiple economies."
        ),
        "DIVERGING": (
            "Mixed signals across economies. Some regions expanding while "
            "others are slowing or contracting. Watch for contagion."
        ),
        "UNKNOWN": "Insufficient data to determine aggregate economic momentum.",
    }
    return descs.get(signal, descs["UNKNOWN"])


async def _fetch_oecd_cli() -> dict:
    """Fetch OECD Composite Leading Indicators CSV.

    Returns dict keyed by our short country code, each value is a list
    of (date, cli_value) tuples sorted chronologically.
    """
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=20.0, follow_redirects=True) as c:
            r = await c.get(OECD_CLI_URL)
            if r.status_code != 200:
                logger.warning("OECD CLI fetch failed: HTTP %d", r.status_code)
                return {}

        # Parse CSV with proper reader to handle quoted fields
        reader = csv.DictReader(io.StringIO(r.text))

        # Build per-country time series
        country_data: dict[str, list[tuple[str, float]]] = {}

        for row in reader:
            # The OECD CSV columns include REF_AREA (country code),
            # TIME_PERIOD (YYYY-MM), and OBS_VALUE (the CLI reading).
            ref_area = row.get("REF_AREA") or row.get("Reference area")
            time_period = row.get("TIME_PERIOD") or row.get("Time period")
            obs_value = row.get("OBS_VALUE") or row.get("Observation value")

            if not ref_area or not time_period or not obs_value:
                continue

            short = OECD_COUNTRIES.get(ref_area)
            if not short:
                continue

            try:
                val = float(obs_value)
            except ValueError:
                continue

            if short not in country_data:
                country_data[short] = []
            country_data[short].append((time_period, val))

        # Sort each country's data chronologically
        for key in country_data:
            country_data[key].sort(key=lambda x: x[0])

        return country_data

    except Exception as e:
        logger.warning("OECD CLI fetch error: %s", e)
        return {}


async def _fetch_zew() -> list[tuple[str, float]]:
    """Fetch ZEW Eurozone Expectations from FRED CSV."""
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
            r = await c.get(f"{FRED_BASE}{ZEW_SERIES}")
            if r.status_code != 200:
                logger.warning("ZEW FRED fetch failed: HTTP %d", r.status_code)
                return []
            return _parse_fred_csv(r.text)
    except Exception as e:
        logger.warning("ZEW fetch error: %s", e)
        return []


async def get_eu_sentiment() -> dict:
    """Get European economic sentiment from OECD CLI + ZEW.

    Returns combined sentiment data with per-country CLI indicators,
    ZEW eurozone expectations, and an aggregate regime signal.
    """
    if "eu_sentiment" in _cache:
        return _cache["eu_sentiment"]

    # Fetch both sources in parallel
    oecd_data, zew_rows = await asyncio.gather(
        _fetch_oecd_cli(),
        _fetch_zew(),
    )

    # Build per-country indicators from OECD CLI
    indicators: dict[str, dict] = {}

    for short_code in OECD_COUNTRIES.values():
        series = oecd_data.get(short_code, [])
        if not series:
            indicators[short_code] = {
                "cli": None,
                "cli_prev": None,
                "trend": "UNKNOWN",
                "history": [],
            }
            continue

        latest_val = series[-1][1]
        prev_val = series[-2][1] if len(series) >= 2 else None

        indicators[short_code] = {
            "cli": round(latest_val, 2),
            "cli_prev": round(prev_val, 2) if prev_val is not None else None,
            "trend": _cli_trend(latest_val),
            "history": [
                {"date": d, "value": round(v, 2)} for d, v in series[-24:]
            ],
        }

    # ZEW Eurozone Expectations
    zew_result: dict = {}
    if zew_rows:
        zew_val = zew_rows[-1][1]
        zew_prev = zew_rows[-2][1] if len(zew_rows) >= 2 else None
        zew_result = {
            "value": round(zew_val, 1),
            "prev": round(zew_prev, 1) if zew_prev is not None else None,
            "signal": _zew_signal(zew_val),
            "history": [
                {"date": d, "value": round(v, 1)} for d, v in zew_rows[-36:]
            ],
        }
    else:
        zew_result = {
            "value": None,
            "prev": None,
            "signal": "UNKNOWN",
            "history": [],
        }

    # Aggregate signal
    agg = _aggregate_signal(indicators)

    result = {
        "indicators": indicators,
        "zew_eurozone": zew_result,
        "aggregate_signal": agg,
        "description": _aggregate_description(agg),
    }

    _cache["eu_sentiment"] = result
    return result
