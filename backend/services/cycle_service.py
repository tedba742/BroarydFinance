"""
Cycle Detection Service — FFT-based dominant cycle identification.

Uses Fast Fourier Transform to decompose price histories into frequency
components, identifies the top dominant cycles, and projects current
cycle phase (rising/peaking/declining/bottoming).

Inspired by Armstrong's ECM cycle analysis but data-driven rather
than fixed-period.
"""
import logging
import math

import numpy as np
from cachetools import TTLCache

from config import settings

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_quotes)

# Assets to analyze (most liquid, meaningful cycles)
CYCLE_ASSETS = {
    "SPX": "S&P 500",
    "NDX": "NASDAQ",
    "STOXX50": "Euro Stoxx 50",
    "NIKKEI": "Nikkei 225",
    "GOLD": "Gold",
    "WTI": "Crude Oil",
    "DXY": "US Dollar",
    "UST": "10Y Yield",
    "VIX": "VIX",
    "COPPER": "Copper",
}

# Minimum/maximum cycle periods to consider (in trading days)
MIN_CYCLE_DAYS = 10    # ~2 weeks
MAX_CYCLE_DAYS = 120   # ~6 months (limited by our 6mo data window)


def _detrend(prices: list[float]) -> np.ndarray:
    """Remove linear trend from price series for cleaner FFT."""
    n = len(prices)
    x = np.arange(n, dtype=np.float64)
    y = np.array(prices, dtype=np.float64)

    # Log prices for multiplicative detrending
    y_log = np.log(y)

    # Linear regression
    x_mean = x.mean()
    y_mean = y_log.mean()
    slope = np.sum((x - x_mean) * (y_log - y_mean)) / np.sum((x - x_mean) ** 2)
    intercept = y_mean - slope * x_mean

    # Detrended = residuals from trend
    trend = slope * x + intercept
    return y_log - trend


def _find_dominant_cycles(
    closes: list[float],
    n_cycles: int = 3,
) -> list[dict]:
    """Find dominant cycles using FFT.

    Returns top n_cycles sorted by amplitude, each with:
      period_days, period_weeks, amplitude, phase, current_position
    """
    if len(closes) < MIN_CYCLE_DAYS * 2:
        return []

    # Detrend
    detrended = _detrend(closes)
    n = len(detrended)

    # Apply Hanning window to reduce spectral leakage
    window = np.hanning(n)
    windowed = detrended * window

    # FFT
    fft_vals = np.fft.rfft(windowed)
    freqs = np.fft.rfftfreq(n, d=1.0)  # d=1 trading day
    amplitudes = np.abs(fft_vals) / n
    phases = np.angle(fft_vals)

    # Convert to periods and filter
    cycles = []
    for i in range(1, len(freqs)):  # skip DC component
        if freqs[i] == 0:
            continue
        period = 1.0 / freqs[i]  # in trading days
        if period < MIN_CYCLE_DAYS or period > MAX_CYCLE_DAYS:
            continue

        amplitude = float(amplitudes[i]) * 2  # *2 for one-sided spectrum
        phase = float(phases[i])

        cycles.append({
            "freq_idx": i,
            "period_days": round(period, 1),
            "period_weeks": round(period / 5, 1),
            "amplitude": round(amplitude, 4),
            "phase_rad": round(phase, 3),
        })

    # Sort by amplitude (strongest first)
    cycles.sort(key=lambda c: c["amplitude"], reverse=True)
    top = cycles[:n_cycles]

    # For each cycle, determine current phase position
    for c in top:
        period = c["period_days"]
        phase = c["phase_rad"]

        # Current position in cycle (0 to 1, where 0=trough, 0.25=rising, 0.5=peak, 0.75=declining)
        # The phase from FFT tells us where we are relative to the cosine wave
        # We reconstruct the cycle value at the last data point
        t = n - 1  # last index
        freq = 1.0 / period
        cycle_value = math.cos(2 * math.pi * freq * t + phase)

        # Map cosine value to phase label
        # cos = 1 → peak, cos = -1 → trough
        # derivative tells us direction
        cycle_deriv = -math.sin(2 * math.pi * freq * t + phase)

        if cycle_value > 0.3:
            if cycle_deriv < 0:
                phase_label = "PEAKING"
            else:
                phase_label = "RISING"
        elif cycle_value < -0.3:
            if cycle_deriv > 0:
                phase_label = "BOTTOMING"
            else:
                phase_label = "DECLINING"
        else:
            if cycle_deriv > 0:
                phase_label = "RISING"
            else:
                phase_label = "DECLINING"

        c["current_phase"] = phase_label
        c["cycle_value"] = round(cycle_value, 3)

        # Estimate days to next turning point
        # From current position, when does the derivative change sign?
        for future_t in range(1, int(period) + 1):
            future_val = math.cos(2 * math.pi * freq * (t + future_t) + phase)
            future_deriv = -math.sin(2 * math.pi * freq * (t + future_t) + phase)
            if (cycle_deriv > 0 and future_deriv <= 0) or (cycle_deriv <= 0 and future_deriv > 0):
                c["days_to_turn"] = future_t
                c["next_turn"] = "PEAK" if future_deriv <= 0 and cycle_deriv > 0 else "TROUGH"
                break

        # Remove internal fields
        c.pop("freq_idx", None)
        c.pop("phase_rad", None)

    return top


def _compute_cycle_composite(cycles: list[dict], n_forward: int = 60) -> list[dict]:
    """Project composite cycle forward n_forward trading days.

    Returns list of {day, value} where value is the sum of all cycle components.
    """
    if not cycles:
        return []

    projection = []
    for day in range(-30, n_forward + 1):  # 30 days back + n_forward forward
        total = 0
        for c in cycles:
            period = c["period_days"]
            freq = 1.0 / period
            amp = c["amplitude"]
            phase = c.get("phase_rad", 0)
            # Reconstruct normalized cycle
            total += amp * math.cos(2 * math.pi * freq * day + phase)

        projection.append({
            "day": day,
            "value": round(total, 4),
            "is_future": day > 0,
        })

    return projection


async def get_cycle_analysis() -> dict:
    """Analyze dominant cycles for key assets."""
    if "cycles" in _cache:
        return _cache["cycles"]

    from services.correlation_service import _fetch_closes, ASSETS

    results = []
    for asset_key, asset_label in CYCLE_ASSETS.items():
        symbol = ASSETS.get(asset_key)
        if not symbol:
            continue

        closes = await _fetch_closes(symbol, range_str="6mo", interval="1d")
        if len(closes) < MIN_CYCLE_DAYS * 3:
            logger.warning("Insufficient data for cycle analysis: %s (%d points)", asset_key, len(closes))
            continue

        cycles = _find_dominant_cycles(closes, n_cycles=3)
        if not cycles:
            continue

        # Overall cycle assessment
        primary = cycles[0]
        results.append({
            "asset": asset_key,
            "label": asset_label,
            "data_points": len(closes),
            "cycles": cycles,
            "primary_phase": primary["current_phase"],
            "primary_period_weeks": primary["period_weeks"],
            "days_to_turn": primary.get("days_to_turn"),
            "next_turn": primary.get("next_turn"),
        })

    # Cross-asset cycle alignment
    phases = [r["primary_phase"] for r in results]
    rising_count = sum(1 for p in phases if p in ("RISING", "BOTTOMING"))
    declining_count = sum(1 for p in phases if p in ("DECLINING", "PEAKING"))

    if rising_count > declining_count * 2:
        alignment = "BULLISH_CONVERGENCE"
        alignment_desc = "Majority of assets in rising/bottoming phase — cyclical tailwind."
    elif declining_count > rising_count * 2:
        alignment = "BEARISH_CONVERGENCE"
        alignment_desc = "Majority of assets in declining/peaking phase — cyclical headwind."
    elif abs(rising_count - declining_count) <= 2:
        alignment = "MIXED"
        alignment_desc = "No dominant cycle direction — cross-asset cycles are dispersed."
    else:
        alignment = "TRANSITIONING"
        alignment_desc = "Cycles are shifting — watch for convergence in coming weeks."

    result = {
        "assets": results,
        "alignment": alignment,
        "alignment_description": alignment_desc,
        "rising_count": rising_count,
        "declining_count": declining_count,
        "total_assets": len(results),
        "error": None,
    }
    _cache["cycles"] = result
    return result
