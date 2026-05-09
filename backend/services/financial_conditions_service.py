"""
Financial Conditions Index — Chicago Fed NFCI + St. Louis STLFSI2.
Core Howard Marks indicator: loose conditions breed excess, tight conditions create opportunity.
NFCI: positive = tighter than average, negative = looser than average (z-score).
"""
import asyncio
from datetime import datetime, timedelta

import httpx
from cachetools import TTLCache

_cache: TTLCache = TTLCache(maxsize=2, ttl=43200)  # 12h — FRED rate limits

FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv"

SERIES = {
    "nfci": "NFCI",
    "nfci_credit": "NFCICREDIT",
    "nfci_risk": "NFCIRISK",
    "nfci_leverage": "NFCILEVERAGE",
    "stlfsi": "STLFSI2",
}


async def _fetch_fred(series_id: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    end = datetime.now().strftime("%Y-%m-%d")
    start = (datetime.now() - timedelta(days=365 * 3)).strftime("%Y-%m-%d")
    url = f"{FRED_BASE}?id={series_id}&cosd={start}&coed={end}"
    try:
        r = await client.get(url, timeout=15.0)
        if r.status_code != 200:
            return []
        rows = []
        for line in r.text.strip().split("\n")[1:]:
            parts = line.strip().split(",")
            if len(parts) == 2 and parts[1] not in (".", ""):
                try:
                    rows.append((parts[0], float(parts[1])))
                except ValueError:
                    continue
        return rows
    except Exception:
        return []


def _latest(data: list[tuple[str, float]]) -> tuple[str | None, float | None]:
    return data[-1] if data else (None, None)


def _abs_change(data: list[tuple[str, float]], n: int) -> float | None:
    if len(data) <= n:
        return None
    return round(data[-1][1] - data[-(n + 1)][1], 4)


async def get_financial_conditions() -> dict:
    if "data" in _cache:
        return _cache["data"]

    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(*[_fetch_fred(sid, client) for sid in SERIES.values()])

    raw = dict(zip(SERIES.keys(), results))

    nfci_date, nfci_val = _latest(raw["nfci"])
    stlfsi_date, stlfsi_val = _latest(raw["stlfsi"])

    # NFCI signal (positive = tight, negative = loose)
    if nfci_val is not None:
        if nfci_val > 0.5:
            nfci_signal = "VERY_TIGHT"
        elif nfci_val > 0:
            nfci_signal = "TIGHT"
        elif nfci_val > -0.5:
            nfci_signal = "LOOSE"
        else:
            nfci_signal = "VERY_LOOSE"
    else:
        nfci_signal = "UNKNOWN"

    # STLFSI2 signal
    if stlfsi_val is not None:
        if stlfsi_val > 1.0:
            stress_signal = "HIGH_STRESS"
        elif stlfsi_val > 0:
            stress_signal = "ABOVE_AVERAGE"
        elif stlfsi_val > -1.0:
            stress_signal = "BELOW_AVERAGE"
        else:
            stress_signal = "LOW_STRESS"
    else:
        stress_signal = "UNKNOWN"

    _, credit_val = _latest(raw["nfci_credit"])
    _, risk_val = _latest(raw["nfci_risk"])
    _, leverage_val = _latest(raw["nfci_leverage"])

    nfci_history = [{"date": d, "value": v} for d, v in raw["nfci"][-156:]]  # ~3yr weekly
    stlfsi_history = [{"date": d, "value": v} for d, v in raw["stlfsi"][-156:]]

    if nfci_signal in ("VERY_LOOSE", "LOOSE"):
        desc = "Financial conditions are loose — credit is easy, risk appetite high. Marks: 'The market is setting up for a fall.'"
    elif nfci_signal in ("TIGHT", "VERY_TIGHT"):
        desc = "Financial conditions are tight — credit constrained. Marks: 'This is when the best bargains emerge.'"
    else:
        desc = "Financial conditions near average."

    result = {
        "nfci": {
            "value": round(nfci_val, 4) if nfci_val is not None else None,
            "date": nfci_date,
            "signal": nfci_signal,
            "change_1m": _abs_change(raw["nfci"], 4),
            "change_3m": _abs_change(raw["nfci"], 13),
            "change_1y": _abs_change(raw["nfci"], 52),
            "history": nfci_history,
        },
        "sub_indices": {
            "credit": round(credit_val, 4) if credit_val is not None else None,
            "risk": round(risk_val, 4) if risk_val is not None else None,
            "leverage": round(leverage_val, 4) if leverage_val is not None else None,
        },
        "stlfsi": {
            "value": round(stlfsi_val, 4) if stlfsi_val is not None else None,
            "date": stlfsi_date,
            "signal": stress_signal,
            "history": stlfsi_history,
        },
        "description": desc,
    }
    _cache["data"] = result
    return result
