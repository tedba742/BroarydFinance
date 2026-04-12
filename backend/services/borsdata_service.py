"""
Börsdata CSV import — reads screener export files for stock fundamentals.

Drop a Borsdata_*.csv file in backend/ or backend/data/ and this service
will parse it automatically. All companies are loaded (no ticker map needed).
"""
import csv
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

_BASE_DIR = Path(__file__).parent.parent
_DATA_DIR = _BASE_DIR / "data"

# In-memory cache
_companies: list[dict] = []
_file_mtime: float = 0.0

# CSV column name mapping (Swedish -> internal keys)
_COL_MAP = {
    "Bolagsnamn": "name",
    "Aktiekurs - Senaste": "price",
    "Medelvärde - MA 200d": "ma_200d",
    "ROIC - Senaste": "roic",
    "ROIC - Snitt 5år": "roic_5y_avg",
    "P/E - Senaste": "pe_ratio",
    "P/E - Snitt 3år": "pe_3y_avg",
    "EK Tillväxt - År. tillv. 3år": "equity_growth_3y",
    "ROE - Senaste": "roe",
    "EBIT Tillväxt - Y-Y Tillväxt": "ebit_growth_yoy",
    "ROC - Snitt 3år": "roc_3y_avg",
    "EK Tillväxt - År. tillv. 1år": "equity_growth_1y",
    "Kassa - Per Aktie": "cash_per_share",
    "FCF / Aktie - År. tillv. 1år": "fcf_per_share_growth_1y",
    "N.skuld/Ebitda - Senaste": "net_debt_ebitda",
    "Direktav. - Senaste": "dividend_yield",
    "Vinsttillväxt - År. tillv. 3år": "earnings_growth_3y",
    "Antal Aktier - År. tillv. 3år": "share_change_3y",
    "PEG - Senaste": "peg_ratio",
    "Vinstmarg - Senaste": "profit_margin",
}


def _parse_number(val: str) -> float | None:
    """Parse Swedish-format number: comma decimal, optional % suffix."""
    if not val or val.strip() in ("", "-", "—"):
        return None
    v = val.strip().replace("%", "").replace("\xa0", "").replace(" ", "")
    v = v.replace(",", ".")
    try:
        return float(v)
    except ValueError:
        return None


def _find_latest_csv() -> Path | None:
    """Find the most recent Borsdata_*.csv file."""
    candidates = []
    for d in [_BASE_DIR, _DATA_DIR]:
        if d.exists():
            candidates.extend(d.glob("Borsdata_*.csv"))
            candidates.extend(d.glob("borsdata_*.csv"))
    if not candidates:
        return None
    return max(candidates, key=lambda p: p.stat().st_mtime)


def _reload_if_needed() -> None:
    """Re-parse the CSV if the file has changed."""
    global _companies, _file_mtime

    csv_path = _find_latest_csv()
    if not csv_path:
        return

    mtime = csv_path.stat().st_mtime
    if mtime == _file_mtime and _companies:
        return

    logger.info("Loading Börsdata CSV: %s", csv_path.name)

    new_data: list[dict] = []
    try:
        with open(csv_path, encoding="utf-8-sig") as f:
            reader = csv.DictReader(f, delimiter=";")
            for row in reader:
                name = row.get("Bolagsnamn", "").strip()
                if not name:
                    continue

                borsdata_id = row.get("Börsdata ID", "").strip()

                parsed: dict = {"id": borsdata_id, "name": name}
                for csv_col, key in _COL_MAP.items():
                    if key == "name":
                        continue
                    raw = row.get(csv_col, "")
                    parsed[key] = _parse_number(raw)

                new_data.append(parsed)

    except Exception as e:
        logger.error("Failed to parse Börsdata CSV: %s", e)
        return

    _companies = new_data
    _file_mtime = mtime
    logger.info("Loaded %d companies from Börsdata CSV", len(new_data))


def get_all_companies() -> list[dict]:
    """Get all loaded companies."""
    _reload_if_needed()
    return _companies
