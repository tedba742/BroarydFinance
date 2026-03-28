from models.bond import BondSeries
from services.riksbank_service import fetch_all_bonds, get_current_yield, SERIES_MAP
from services import fred_service

# Extra US tenors from US Treasury CSV API (not available on Riksbank)
US_TREASURY_EXTRAS = ["US_2Y", "US_30Y"]


def _yield_n_days_ago(history: list[dict], n: int) -> float | None:
    """Get yield from approximately n trading days ago in the history array.
    History is sorted oldest-first, so [-1] is most recent."""
    if not history or len(history) <= n:
        return history[0]["yield"] if history else None
    return history[-(n + 1)]["yield"]


def _change(current: float | None, ref: float | None) -> float | None:
    """Basis point change (absolute, not percentage)."""
    if current is None or ref is None:
        return None
    return round(current - ref, 3)


def _build_changes(current: float | None, history: list[dict]) -> dict:
    """Calculate 1D, 1W, 1M, 3M, 1Y changes from history."""
    return {
        "change_1d": _change(current, _yield_n_days_ago(history, 1)),
        "change_1w": _change(current, _yield_n_days_ago(history, 5)),
        "change_1m": _change(current, _yield_n_days_ago(history, 21)),
        "change_3m": _change(current, _yield_n_days_ago(history, 63)),
        "change_1y": _change(current, history[0]["yield"] if history else None),
    }


async def get_all_bonds() -> list[BondSeries]:
    data = await fetch_all_bonds()
    bonds = []
    for key, payload in data.items():
        _, country, tenor = SERIES_MAP[key]
        history = payload.get("history", [])
        current = payload.get("current")
        changes = _build_changes(current, history)
        bonds.append(BondSeries(
            country=country,
            tenor=tenor,
            current_yield=current,
            yield_1y_ago=history[0]["yield"] if history else None,
            **changes,
            history=history,
            source="RIKSBANK",
            series_id=SERIES_MAP[key][0],
            stale=current is None,
        ))

    # Add US 2Y and 30Y from US Treasury CSV API
    for key in US_TREASURY_EXTRAS:
        try:
            current = await fred_service.get_current_yield(key)
            ago = await fred_service.get_yield_1y_ago(key)
            history = await fred_service.get_history_list(key)
            changes = _build_changes(current, history)
            bonds.append(BondSeries(
                country="US",
                tenor=key.split("_")[1],
                current_yield=current,
                yield_1y_ago=ago,
                **changes,
                history=history,
                source="TREASURY",
                series_id=key,
                stale=current is None,
            ))
        except Exception:
            pass

    return bonds


async def get_bond_yield_10y(country: str) -> float | None:
    key_map = {
        "US": "US_10Y", "DE": "DE_10Y", "FR": "FR_10Y",
        "UK": "GB_10Y", "GB": "GB_10Y", "JP": "JP_10Y", "SE": "SE_10Y",
        "NL": "NL_10Y", "NO": "NO_10Y", "DK": "DK_10Y", "FI": "FI_10Y",
    }
    key = key_map.get(country.upper())
    return await get_current_yield(key) if key else None
