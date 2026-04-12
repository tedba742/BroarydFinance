"""
Recession Watch — aggregates the best leading recession indicators from FRED.

Indicators:
  1. Sahm Rule (SAHMREALTIME) — real-time recession trigger. ≥0.5 = recession.
  2. 10Y−3M spread (T10Y3M) — the Fed's preferred yield curve measure. Negative = inversion.
  3. Bank lending: C&I loan tightening (DRTSCILM) — Senior Loan Officer Survey.
     Positive = tightening. >30 historically precedes recession by 6-9 months.
  4. Bank lending: credit card tightening (DRTSCLCC) — same survey, consumer side.
  5. Credit card delinquency rate (DRCCLACBS) — quarterly, rising = late-cycle stress.
  6. Mortgage delinquency rate (DRSFRMACBS) — quarterly, rising = housing stress.
  7. Corporate profits / GDP (CP ÷ GDP) — aggregate profit margins. Mean-reverts hard.
  8. 5Y5Y forward inflation (T5YIFR) — Fed's preferred long-run expectations anchor.
  9. ACM Term Premium 10Y (THREEFYTP10) — compensation for duration risk.

All from FRED CSV, no API key needed.
"""
import asyncio
import logging

import httpx
from cachetools import TTLCache

from config import settings

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}


async def _fetch_fred(series_id: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        r = await client.get(url, timeout=15.0)
        if r.status_code != 200:
            logger.warning("FRED %s returned %d", series_id, r.status_code)
            return []
        rows = []
        for line in r.text.strip().split("\n")[1:]:
            parts = line.split(",")
            if len(parts) == 2 and parts[1].strip() not in (".", ""):
                try:
                    rows.append((parts[0].strip(), float(parts[1].strip())))
                except ValueError:
                    continue
        return rows
    except Exception as e:
        logger.error("FRED fetch %s failed: %s", series_id, e)
        return []


def _latest(rows: list[tuple[str, float]]) -> tuple[str | None, float | None]:
    if not rows:
        return None, None
    return rows[-1][0], rows[-1][1]


def _change(rows: list[tuple[str, float]], periods_back: int) -> float | None:
    if len(rows) <= periods_back:
        return None
    return round(rows[-1][1] - rows[-periods_back][1], 3)


def _history_downsampled(rows: list[tuple[str, float]], max_points: int = 200) -> list[dict]:
    if not rows:
        return []
    step = max(1, len(rows) // max_points)
    hist = [{"date": d, "value": v} for d, v in rows[::step]]
    if rows[-1][0] != hist[-1]["date"]:
        hist.append({"date": rows[-1][0], "value": rows[-1][1]})
    return hist


def _sahm_signal(value: float | None) -> tuple[str, str]:
    if value is None:
        return "UNKNOWN", "No Sahm Rule data available."
    if value >= 1.0:
        return "RECESSION", f"Sahm Rule at {value:.2f} — well above 0.50 trigger. Recession confirmed."
    if value >= 0.50:
        return "TRIGGERED", f"Sahm Rule at {value:.2f} — trigger breached (≥0.50). Recession likely underway."
    if value >= 0.30:
        return "WARNING", f"Sahm Rule at {value:.2f} — approaching trigger. Labor market weakening."
    return "CLEAR", f"Sahm Rule at {value:.2f} — well below trigger. No recession signal."


def _curve_signal(spread: float | None) -> tuple[str, str]:
    if spread is None:
        return "UNKNOWN", "No 10Y-3M spread data."
    if spread < -1.0:
        return "DEEPLY_INVERTED", f"10Y-3M at {spread:+.2f}% — deep inversion. Recession typically follows 6-18 months after inversion."
    if spread < 0:
        return "INVERTED", f"10Y-3M at {spread:+.2f}% — inverted. Historically precedes every recession since 1960."
    if spread < 0.25:
        return "FLAT", f"10Y-3M at {spread:+.2f}% — very flat. Often seen during late-cycle transitions."
    if spread < 1.0:
        return "NORMAL", f"10Y-3M at {spread:+.2f}% — normal upward slope."
    return "STEEP", f"10Y-3M at {spread:+.2f}% — steep. Typically early-cycle or post-recession."


def _lending_signal(ci_tightening: float | None, cc_tightening: float | None) -> tuple[str, str]:
    ci = ci_tightening
    cc = cc_tightening
    if ci is None and cc is None:
        return "UNKNOWN", "No bank lending data available."
    parts = []
    if ci is not None:
        parts.append(f"C&I: {ci:+.1f}%")
    if cc is not None:
        parts.append(f"Credit cards: {cc:+.1f}%")
    detail = ", ".join(parts)
    # Use the worse of the two
    worst = max(v for v in [ci, cc] if v is not None)
    if worst > 40:
        return "SEVERE_TIGHTENING", f"Bank lending ({detail}) — severe tightening. Recession typically follows within 6-9 months."
    if worst > 20:
        return "TIGHTENING", f"Bank lending ({detail}) — meaningful tightening. Credit conditions restrictive."
    if worst > 0:
        return "MILD_TIGHTENING", f"Bank lending ({detail}) — modest tightening. Watch for acceleration."
    if worst > -10:
        return "NEUTRAL", f"Bank lending ({detail}) — roughly neutral."
    return "EASING", f"Bank lending ({detail}) — banks actively easing. Supportive for growth."


def _delinquency_signal(cc_delinq: float | None, mtg_delinq: float | None) -> tuple[str, str]:
    if cc_delinq is None and mtg_delinq is None:
        return "UNKNOWN", "No delinquency data available."
    parts = []
    if cc_delinq is not None:
        parts.append(f"Credit card: {cc_delinq:.1f}%")
    if mtg_delinq is not None:
        parts.append(f"Mortgage: {mtg_delinq:.2f}%")
    detail = ", ".join(parts)
    # Credit card delinquency thresholds (historical mean ~2.5%, stress >3.5%)
    if cc_delinq is not None and cc_delinq > 4.0:
        return "STRESS", f"Delinquencies ({detail}) — consumer stress elevated. Late-cycle warning."
    if cc_delinq is not None and cc_delinq > 3.0:
        return "RISING", f"Delinquencies ({detail}) — rising above normal. Consumer strain building."
    return "NORMAL", f"Delinquencies ({detail}) — within normal range."


def _term_premium_signal(value: float | None) -> tuple[str, str]:
    if value is None:
        return "UNKNOWN", "No term premium data."
    if value > 1.0:
        return "HIGH", f"Term premium at {value:+.2f}% — investors demanding significant duration compensation. Bonds repricing."
    if value > 0.2:
        return "POSITIVE", f"Term premium at {value:+.2f}% — positive. Normal compensation for duration risk."
    if value > -0.2:
        return "FLAT", f"Term premium at {value:+.2f}% — near zero. Duration risk uncompensated."
    return "NEGATIVE", f"Term premium at {value:+.2f}% — negative. Bonds expensive, duration risk unpriced."


def _forward_inflation_signal(value: float | None) -> tuple[str, str]:
    if value is None:
        return "UNKNOWN", "No 5Y5Y forward inflation data."
    if value > 2.8:
        return "DEANCHORING", f"5Y5Y forward at {value:.2f}% — above comfort zone. Inflation expectations deanchoring. Fed will be hawkish."
    if value > 2.3:
        return "ELEVATED", f"5Y5Y forward at {value:.2f}% — slightly above 2% target. Watch for persistence."
    if value > 1.8:
        return "ANCHORED", f"5Y5Y forward at {value:.2f}% — well-anchored near 2% target."
    return "LOW", f"5Y5Y forward at {value:.2f}% — below target. Deflationary expectations."


def _profit_margin_signal(ratio: float | None) -> tuple[str, str]:
    if ratio is None:
        return "UNKNOWN", "No corporate profits/GDP data."
    # Historical mean ~6-7%, elevated >10%, peak ~12%
    if ratio > 11:
        return "PEAK", f"Corporate profits/GDP at {ratio:.1f}% — near historical peak. Mean-reversion risk is high."
    if ratio > 8:
        return "ELEVATED", f"Corporate profits/GDP at {ratio:.1f}% — above long-run average (~7%). Room for margin compression."
    if ratio > 6:
        return "NORMAL", f"Corporate profits/GDP at {ratio:.1f}% — near long-run average."
    return "DEPRESSED", f"Corporate profits/GDP at {ratio:.1f}% — below average. Recovery potential if economy holds."


def _lei_signal(value: float | None, change_6m: float | None) -> tuple[str, str]:
    """Conference Board LEI. 6 consecutive monthly declines = recession signal."""
    if value is None:
        return "UNKNOWN", "No Conference Board LEI data."
    if change_6m is not None and change_6m < -3.0:
        return "CONTRACTING", f"LEI at {value:.1f}, down {change_6m:+.1f}% over 6 months — sustained contraction. Historically precedes every recession."
    if change_6m is not None and change_6m < -1.0:
        return "WEAKENING", f"LEI at {value:.1f}, down {change_6m:+.1f}% over 6 months — weakening trend. Watch for persistence."
    if change_6m is not None and change_6m < 0:
        return "FLAT", f"LEI at {value:.1f}, down {change_6m:+.1f}% over 6 months — modest softening."
    return "EXPANDING", f"LEI at {value:.1f}, up {'+' if change_6m and change_6m > 0 else ''}{change_6m if change_6m else '?'}% over 6 months — expansion."


def _temp_employment_signal(rows: list[tuple[str, float]]) -> tuple[str, str]:
    """Temp employment peaks before recessions. Detect YoY decline."""
    if len(rows) < 13:
        return "UNKNOWN", "Insufficient temp employment data."
    current = rows[-1][1]
    yoy = rows[-13][1]
    change_pct = round((current - yoy) / yoy * 100, 1)
    # Also check if we're declining from a peak (max in last 2 years)
    recent_peak = max(v for _, v in rows[-26:]) if len(rows) >= 26 else current
    from_peak_pct = round((current - recent_peak) / recent_peak * 100, 1) if recent_peak else 0

    if change_pct < -5:
        return "PLUNGING", f"Temp employment at {current/1000:.0f}K, YoY: {change_pct:+.1f}%. Severe decline — companies slashing temps. Strong recession signal."
    if change_pct < -2:
        return "DECLINING", f"Temp employment at {current/1000:.0f}K, YoY: {change_pct:+.1f}%, from peak: {from_peak_pct:+.1f}%. Companies cutting temps — early recession warning."
    if change_pct < 0:
        return "SOFTENING", f"Temp employment at {current/1000:.0f}K, YoY: {change_pct:+.1f}%. Modest softening — watch for acceleration."
    return "HEALTHY", f"Temp employment at {current/1000:.0f}K, YoY: {change_pct:+.1f}%. Growing — no recession signal."


def _quit_rate_signal(value: float | None, change_1y: float | None) -> tuple[str, str]:
    """JOLTS quit rate. Falling = workers scared. Historical mean ~2.3%."""
    if value is None:
        return "UNKNOWN", "No JOLTS quit rate data."
    if value < 1.8:
        return "VERY_LOW", f"Quit rate at {value:.1f}% — very low. Workers afraid to leave. Labor demand collapsing."
    if value < 2.1:
        return "LOW", f"Quit rate at {value:.1f}% — below normal (~2.3%). Workers cautious. Cooling labor market."
    if value < 2.5:
        return "NORMAL", f"Quit rate at {value:.1f}% — near historical average. Healthy labor market churn."
    return "STRONG", f"Quit rate at {value:.1f}% — elevated. Workers confident — strong labor demand."


def _continuing_claims_signal(value: float | None, yoy_pct: float | None) -> tuple[str, str]:
    """Continuing claims. Rising = people staying unemployed longer."""
    if value is None:
        return "UNKNOWN", "No continuing claims data."
    val_k = value / 1000  # convert to millions for display if > 1M
    if yoy_pct is not None and yoy_pct > 20:
        return "SURGING", f"Continuing claims at {val_k:.2f}M, YoY: {yoy_pct:+.1f}%. Surging — unemployed can't find work. Recession signal."
    if yoy_pct is not None and yoy_pct > 10:
        return "RISING", f"Continuing claims at {val_k:.2f}M, YoY: {yoy_pct:+.1f}%. Rising — labor market weakening."
    if yoy_pct is not None and yoy_pct > 0:
        return "DRIFTING_UP", f"Continuing claims at {val_k:.2f}M, YoY: {yoy_pct:+.1f}%. Modestly rising."
    return "NORMAL", f"Continuing claims at {val_k:.2f}M, YoY: {yoy_pct:+.1f}% — stable or declining."


def _inventory_sales_signal(value: float | None, change_1y: float | None) -> tuple[str, str]:
    """Inventory/Sales ratio. Rising = destocking ahead, drags GDP."""
    if value is None:
        return "UNKNOWN", "No inventory/sales data."
    if value > 1.45:
        return "BLOATED", f"Inventory/Sales ratio at {value:.2f} — bloated. Destocking cycle likely. GDP drag ahead."
    if value > 1.35:
        return "ELEVATED", f"Inventory/Sales ratio at {value:.2f} — above normal. Inventory build-up."
    if value > 1.25:
        return "NORMAL", f"Inventory/Sales ratio at {value:.2f} — within normal range."
    return "LEAN", f"Inventory/Sales ratio at {value:.2f} — lean inventories. Restocking potential — GDP tailwind."


def _aggregate_signal(signals: dict) -> tuple[str, str, int]:
    """
    Count recession warning flags across all indicators.
    Returns (signal, description, score 0-10).
    """
    score = 0
    flags = []

    sahm_sig = signals.get("sahm", {}).get("signal", "UNKNOWN")
    if sahm_sig == "RECESSION":
        score += 3
        flags.append("Sahm Rule triggered (recession)")
    elif sahm_sig == "TRIGGERED":
        score += 3
        flags.append("Sahm Rule triggered")
    elif sahm_sig == "WARNING":
        score += 1
        flags.append("Sahm Rule warning")

    curve_sig = signals.get("yield_curve_10y3m", {}).get("signal", "UNKNOWN")
    if curve_sig in ("DEEPLY_INVERTED", "INVERTED"):
        score += 2
        flags.append("Yield curve inverted")
    elif curve_sig == "FLAT":
        score += 1
        flags.append("Yield curve flat")

    lending_sig = signals.get("bank_lending", {}).get("signal", "UNKNOWN")
    if lending_sig == "SEVERE_TIGHTENING":
        score += 2
        flags.append("Severe bank tightening")
    elif lending_sig == "TIGHTENING":
        score += 1
        flags.append("Bank tightening")

    delinq_sig = signals.get("delinquencies", {}).get("signal", "UNKNOWN")
    if delinq_sig == "STRESS":
        score += 2
        flags.append("Consumer stress")
    elif delinq_sig == "RISING":
        score += 1
        flags.append("Rising delinquencies")

    lei_sig = signals.get("lei", {}).get("signal", "UNKNOWN")
    if lei_sig == "CONTRACTING":
        score += 2
        flags.append("LEI sustained contraction")
    elif lei_sig == "WEAKENING":
        score += 1
        flags.append("LEI weakening")

    temp_sig = signals.get("temp_employment", {}).get("signal", "UNKNOWN")
    if temp_sig == "PLUNGING":
        score += 2
        flags.append("Temp employment plunging")
    elif temp_sig == "DECLINING":
        score += 1
        flags.append("Temp employment declining")

    quit_sig = signals.get("quit_rate", {}).get("signal", "UNKNOWN")
    if quit_sig == "VERY_LOW":
        score += 2
        flags.append("Quit rate very low")
    elif quit_sig == "LOW":
        score += 1
        flags.append("Quit rate below normal")

    cont_sig = signals.get("continuing_claims", {}).get("signal", "UNKNOWN")
    if cont_sig == "SURGING":
        score += 2
        flags.append("Continuing claims surging")
    elif cont_sig == "RISING":
        score += 1
        flags.append("Continuing claims rising")

    inv_sig = signals.get("inventory_sales", {}).get("signal", "UNKNOWN")
    if inv_sig == "BLOATED":
        score += 1
        flags.append("Inventory bloat")

    # Cap at 10
    score = min(score, 10)

    if score >= 6:
        signal = "HIGH_RISK"
        desc = f"Recession risk HIGH ({score}/10). Active flags: {', '.join(flags)}."
    elif score >= 3:
        signal = "ELEVATED"
        desc = f"Recession risk ELEVATED ({score}/10). Warning flags: {', '.join(flags)}."
    elif score >= 1:
        signal = "WATCH"
        desc = f"Recession risk LOW but present ({score}/10). Minor flags: {', '.join(flags)}."
    else:
        signal = "LOW"
        desc = f"Recession risk LOW ({score}/10). No significant warning flags."

    return signal, desc, score


async def get_recession_watch() -> dict:
    """Full recession watch dashboard with all indicators."""
    if "rw" in _cache:
        return _cache["rw"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        (
            sahm_rows, t10y3m_rows, ci_rows, cc_rows,
            cc_delinq_rows, mtg_delinq_rows,
            cp_rows, gdp_rows,
            fwd_infl_rows, term_prem_rows,
            lei_rows, temp_rows, quit_rows,
            ccsa_rows, isratio_rows,
        ) = await asyncio.gather(
            _fetch_fred("SAHMREALTIME", c),
            _fetch_fred("T10Y3M", c),
            _fetch_fred("DRTSCILM", c),
            _fetch_fred("DRTSCLCC", c),
            _fetch_fred("DRCCLACBS", c),
            _fetch_fred("DRSFRMACBS", c),
            _fetch_fred("CP", c),
            _fetch_fred("GDP", c),
            _fetch_fred("T5YIFR", c),
            _fetch_fred("THREEFYTP10", c),
            _fetch_fred("USSLIND", c),
            _fetch_fred("TEMPHELPS", c),
            _fetch_fred("JTSQUR", c),
            _fetch_fred("CCSA", c),
            _fetch_fred("ISRATIO", c),
        )

    # --- Sahm Rule ---
    sahm_date, sahm_val = _latest(sahm_rows)
    sahm_sig, sahm_desc = _sahm_signal(sahm_val)

    # --- 10Y-3M Yield Curve ---
    curve_date, curve_val = _latest(t10y3m_rows)
    curve_sig, curve_desc = _curve_signal(curve_val)

    # --- Bank Lending Standards ---
    _, ci_val = _latest(ci_rows)
    _, cc_val = _latest(cc_rows)
    lending_sig, lending_desc = _lending_signal(ci_val, cc_val)

    # --- Delinquency Rates ---
    _, cc_delinq_val = _latest(cc_delinq_rows)
    _, mtg_delinq_val = _latest(mtg_delinq_rows)
    delinq_sig, delinq_desc = _delinquency_signal(cc_delinq_val, mtg_delinq_val)

    # --- Corporate Profits / GDP ---
    cp_gdp_ratio: float | None = None
    if cp_rows and gdp_rows:
        # Both quarterly, align by date
        gdp_map = dict(gdp_rows)
        # Find latest date present in both
        cp_dates = [d for d, _ in cp_rows]
        for d in reversed(cp_dates):
            if d in gdp_map:
                # CP is in billions, GDP is in billions
                cp_gdp_ratio = round(cp_rows[cp_dates.index(d)][1] / gdp_map[d] * 100, 1)
                break
    margin_sig, margin_desc = _profit_margin_signal(cp_gdp_ratio)

    # --- 5Y5Y Forward Inflation ---
    fwd_date, fwd_val = _latest(fwd_infl_rows)
    fwd_sig, fwd_desc = _forward_inflation_signal(fwd_val)

    # --- Term Premium ---
    tp_date, tp_val = _latest(term_prem_rows)
    tp_sig, tp_desc = _term_premium_signal(tp_val)

    # --- Conference Board LEI ---
    lei_date, lei_val = _latest(lei_rows)
    lei_change_6m = None
    if len(lei_rows) > 6:
        lei_change_6m = round((lei_rows[-1][1] - lei_rows[-7][1]) / lei_rows[-7][1] * 100, 1)
    lei_sig, lei_desc = _lei_signal(lei_val, lei_change_6m)

    # --- Temp Employment ---
    temp_sig, temp_desc = _temp_employment_signal(temp_rows)
    temp_date, temp_val = _latest(temp_rows)
    temp_yoy = None
    if len(temp_rows) > 13:
        temp_yoy = round((temp_rows[-1][1] - temp_rows[-13][1]) / temp_rows[-13][1] * 100, 1)

    # --- JOLTS Quit Rate ---
    quit_date, quit_val = _latest(quit_rows)
    quit_change_1y = None
    if len(quit_rows) > 12:
        quit_change_1y = round(quit_rows[-1][1] - quit_rows[-13][1], 1)
    quit_sig, quit_desc = _quit_rate_signal(quit_val, quit_change_1y)

    # --- Continuing Claims ---
    ccsa_date, ccsa_val = _latest(ccsa_rows)
    ccsa_yoy = None
    if len(ccsa_rows) > 52:
        ccsa_yoy = round((ccsa_rows[-1][1] - ccsa_rows[-53][1]) / ccsa_rows[-53][1] * 100, 1)
    ccsa_sig, ccsa_desc = _continuing_claims_signal(ccsa_val, ccsa_yoy)

    # --- Inventory / Sales Ratio ---
    isratio_date, isratio_val = _latest(isratio_rows)
    isratio_change_1y = None
    if len(isratio_rows) > 12:
        isratio_change_1y = round(isratio_rows[-1][1] - isratio_rows[-13][1], 3)
    isratio_sig, isratio_desc = _inventory_sales_signal(isratio_val, isratio_change_1y)

    # Build indicator dict for aggregation
    indicators = {
        "sahm": {
            "name": "Sahm Rule",
            "value": sahm_val,
            "date": sahm_date,
            "signal": sahm_sig,
            "description": sahm_desc,
            "threshold": 0.50,
            "history": _history_downsampled(sahm_rows),
        },
        "yield_curve_10y3m": {
            "name": "10Y-3M Spread",
            "value": curve_val,
            "date": curve_date,
            "signal": curve_sig,
            "description": curve_desc,
            "change_1m": _change(t10y3m_rows, 22),
            "change_3m": _change(t10y3m_rows, 66),
            "history": _history_downsampled(t10y3m_rows),
        },
        "bank_lending": {
            "name": "Bank Lending Standards",
            "ci_tightening": ci_val,
            "cc_tightening": cc_val,
            "signal": lending_sig,
            "description": lending_desc,
            "ci_history": _history_downsampled(ci_rows),
            "cc_history": _history_downsampled(cc_rows),
        },
        "delinquencies": {
            "name": "Delinquency Rates",
            "cc_delinquency": cc_delinq_val,
            "mtg_delinquency": mtg_delinq_val,
            "signal": delinq_sig,
            "description": delinq_desc,
            "cc_history": _history_downsampled(cc_delinq_rows),
            "mtg_history": _history_downsampled(mtg_delinq_rows),
        },
        "profit_margins": {
            "name": "Corporate Profits / GDP",
            "value": cp_gdp_ratio,
            "signal": margin_sig,
            "description": margin_desc,
        },
        "forward_inflation": {
            "name": "5Y5Y Forward Inflation",
            "value": fwd_val,
            "date": fwd_date,
            "signal": fwd_sig,
            "description": fwd_desc,
            "history": _history_downsampled(fwd_infl_rows),
        },
        "term_premium": {
            "name": "ACM Term Premium (10Y)",
            "value": tp_val,
            "date": tp_date,
            "signal": tp_sig,
            "description": tp_desc,
            "change_1m": _change(term_prem_rows, 22),
            "change_3m": _change(term_prem_rows, 66),
            "history": _history_downsampled(term_prem_rows),
        },
        "lei": {
            "name": "Conference Board LEI",
            "value": lei_val,
            "date": lei_date,
            "signal": lei_sig,
            "description": lei_desc,
            "change_6m_pct": lei_change_6m,
            "history": _history_downsampled(lei_rows),
        },
        "temp_employment": {
            "name": "Temp Employment",
            "value": round(temp_val / 1000, 0) if temp_val else None,
            "date": temp_date,
            "signal": temp_sig,
            "description": temp_desc,
            "yoy_pct": temp_yoy,
            "history": _history_downsampled(temp_rows),
        },
        "quit_rate": {
            "name": "JOLTS Quit Rate",
            "value": quit_val,
            "date": quit_date,
            "signal": quit_sig,
            "description": quit_desc,
            "change_1y": quit_change_1y,
            "history": _history_downsampled(quit_rows),
        },
        "continuing_claims": {
            "name": "Continuing Claims",
            "value": ccsa_val,
            "date": ccsa_date,
            "signal": ccsa_sig,
            "description": ccsa_desc,
            "yoy_pct": ccsa_yoy,
            "history": _history_downsampled(ccsa_rows),
        },
        "inventory_sales": {
            "name": "Inventory / Sales Ratio",
            "value": isratio_val,
            "date": isratio_date,
            "signal": isratio_sig,
            "description": isratio_desc,
            "change_1y": isratio_change_1y,
            "history": _history_downsampled(isratio_rows),
        },
    }

    agg_signal, agg_desc, agg_score = _aggregate_signal(indicators)

    result = {
        "signal": agg_signal,
        "description": agg_desc,
        "score": agg_score,
        "indicators": indicators,
    }
    _cache["rw"] = result
    return result
