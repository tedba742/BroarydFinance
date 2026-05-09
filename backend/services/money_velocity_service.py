"""
M2 Money Velocity — how fast money circulates through the economy.

Source (FRED CSV, no API key):
  - M2V  : Velocity of M2 Money Stock (quarterly, ratio of GDP/M2)
  - M2SL : M2 Money Stock (monthly, billions, seasonally adjusted)

Velocity = nominal GDP / M2. When velocity falls, each dollar of money
supply generates less economic activity — even if M2 grows, the economy
can stagnate ("pushing on a string"). Persistently low velocity with
rising M2 = trapped liquidity (money sitting in savings/reserves, not
being spent or invested).
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}
FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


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


def _qoq(rows: list[tuple[str, float]]) -> float | None:
    """Quarter-over-quarter change (absolute, not percentage)."""
    if len(rows) >= 2:
        return round(rows[-1][1] - rows[-2][1], 3)
    return None


def _yoy_quarterly(rows: list[tuple[str, float]]) -> float | None:
    """Year-over-year change for quarterly data (4 quarters back)."""
    if len(rows) > 4:
        return round(rows[-1][1] - rows[-4][1], 3)
    return None


def _trend_direction(rows: list[tuple[str, float]], lookback: int = 4) -> str:
    """Determine trend from last N quarters.

    Fits a simple direction: if 3+ of last 4 quarters rose, UP.
    If 3+ fell, DOWN. Otherwise FLAT.
    """
    if len(rows) < lookback + 1:
        return "FLAT"

    recent = rows[-(lookback + 1):]
    ups = sum(1 for i in range(1, len(recent)) if recent[i][1] > recent[i - 1][1])
    downs = sum(1 for i in range(1, len(recent)) if recent[i][1] < recent[i - 1][1])

    if ups >= 3:
        return "UP"
    if downs >= 3:
        return "DOWN"
    return "FLAT"


def _signal_velocity(value: float | None, qoq: float | None) -> str:
    """Classify money velocity signal.

    Thresholds:
      Rising + above 1.2 = ACCELERATING
      Small changes       = STABLE
      Falling             = DECELERATING
      Below 1.0           = STALLING (deflationary risk)
    """
    if value is None:
        return "UNKNOWN"
    if value < 1.0:
        return "STALLING"
    if qoq is not None:
        if qoq > 0.02 and value > 1.2:
            return "ACCELERATING"
        if abs(qoq) <= 0.02:
            return "STABLE"
        if qoq < -0.02:
            return "DECELERATING"
    return "STABLE"


def _m2_growth_context(m2_rows: list[tuple[str, float]], velocity_signal: str) -> str:
    """Contextualise M2 growth relative to velocity."""
    if len(m2_rows) < 13:
        return "Insufficient M2 data for context."

    # M2 YoY growth (monthly, so 12 months back)
    m2_yoy_pct = (m2_rows[-1][1] - m2_rows[-12][1]) / m2_rows[-12][1] * 100

    if m2_yoy_pct > 5 and velocity_signal in ("DECELERATING", "STALLING"):
        return (
            f"M2 growing {m2_yoy_pct:+.1f}% YoY but velocity falling — "
            f"trapped liquidity. Money supply expanding but not circulating. "
            f"Often precedes asset inflation without real economic growth."
        )
    if m2_yoy_pct > 5 and velocity_signal == "ACCELERATING":
        return (
            f"M2 growing {m2_yoy_pct:+.1f}% YoY with rising velocity — "
            f"inflationary impulse. Both money supply and turnover increasing."
        )
    if m2_yoy_pct < 0 and velocity_signal in ("ACCELERATING", "STABLE"):
        return (
            f"M2 contracting {m2_yoy_pct:+.1f}% YoY but velocity holding — "
            f"tightening without collapse. Economy adjusting to less money."
        )
    if m2_yoy_pct < 0 and velocity_signal in ("DECELERATING", "STALLING"):
        return (
            f"M2 contracting {m2_yoy_pct:+.1f}% YoY and velocity falling — "
            f"deflationary double-whammy. Less money circulating more slowly."
        )
    return (
        f"M2 growth {m2_yoy_pct:+.1f}% YoY with {velocity_signal.lower()} velocity — "
        f"balanced monetary conditions."
    )


async def _fetch_fred(series: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    """Fetch a single FRED CSV series."""
    try:
        r = await client.get(f"{FRED_BASE}{series}", timeout=15.0)
        if r.status_code != 200:
            return []
        return _parse_fred_csv(r.text)
    except Exception:
        return []


async def get_money_velocity() -> dict:
    """Fetch M2 velocity and M2 money stock, compute signals and context."""
    if "velocity" in _cache:
        return _cache["velocity"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        try:
            m2v_rows, m2_rows = await asyncio.gather(
                _fetch_fred("M2V", c),
                _fetch_fred("M2SL", c),
            )
        except Exception:
            return {"error": "Could not fetch money velocity data."}

    if not m2v_rows:
        return {
            "velocity": None,
            "prev_quarter": None,
            "change_qoq": None,
            "change_yoy": None,
            "signal": "UNKNOWN",
            "trend": "FLAT",
            "description": "M2 velocity data unavailable from FRED.",
            "history": [],
            "m2_growth_adjusted": "No data.",
        }

    current = m2v_rows[-1][1]
    prev = m2v_rows[-2][1] if len(m2v_rows) >= 2 else None
    change_qoq = _qoq(m2v_rows)
    change_yoy = _yoy_quarterly(m2v_rows)
    trend = _trend_direction(m2v_rows, lookback=4)
    signal = _signal_velocity(current, change_qoq)

    # Build description
    desc_parts = [f"M2 velocity at {current:.3f}"]
    if change_qoq is not None:
        desc_parts.append(f"QoQ change {change_qoq:+.3f}")
    if change_yoy is not None:
        desc_parts.append(f"YoY change {change_yoy:+.3f}")

    signal_descs = {
        "ACCELERATING": "Money circulating faster — inflationary pressure building.",
        "STABLE": "Velocity roughly stable — neutral monetary conditions.",
        "DECELERATING": "Money slowing down — disinflationary signal.",
        "STALLING": "Velocity below 1.0 — money not circulating, deflationary risk.",
    }
    desc = f"{'. '.join(desc_parts)}. {signal_descs.get(signal, '')}"

    # M2 growth context
    m2_context = _m2_growth_context(m2_rows, signal)

    # History: last 40 quarters (10 years)
    history = [{"date": d, "value": v} for d, v in m2v_rows[-40:]]

    result = {
        "velocity": round(current, 3),
        "prev_quarter": round(prev, 3) if prev is not None else None,
        "change_qoq": change_qoq,
        "change_yoy": change_yoy,
        "signal": signal,
        "trend": trend,
        "description": desc,
        "history": history,
        "m2_growth_adjusted": m2_context,
    }
    _cache["velocity"] = result
    return result
