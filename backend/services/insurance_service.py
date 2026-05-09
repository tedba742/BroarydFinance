"""
Insurance analysis service.

Curated universe of P&C / specialty insurance compounders with:
  - Sector dashboard (avg combined ratio, hard/soft market signal)
  - Per-company AI analysis using insurance-specific schema
  - Educational checklist content (the "what to look for" framework)

Data sources by company:
  - EDGAR-eligible (US/Bermuda SEC filers): full EDGAR pipeline
  - Non-EDGAR (EU/UK/Nordic/Canadian): web research + seeded metrics from
    backend/data/insurance_universe.json

Insurance metrics differ fundamentally from generic stocks. Combined Ratio
is the single most important number — sub-100% means underwriting profit
(the float is then truly "free leverage" in the Buffett sense).
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import date
from pathlib import Path

from cachetools import TTLCache

from config import settings
from services.web_research_service import research_company, _search_and_fetch
from services.regime_service import get_regime
from services.fred_service import get_current_yield
from services.ai_analysis_service import (
    _ollama_call_bounded,
    summarize_company_filings,
)

logger = logging.getLogger(__name__)

UNIVERSE_PATH = Path(__file__).parent.parent / "data" / "insurance_universe.json"

_cache: TTLCache = TTLCache(maxsize=64, ttl=1800)
_analysis_cache: TTLCache = TTLCache(maxsize=64, ttl=3600)


# ---------------------------------------------------------------------------
# Universe loader
# ---------------------------------------------------------------------------

def load_universe() -> dict:
    """Read the curated insurance universe JSON. Returns the full document."""
    try:
        return json.loads(UNIVERSE_PATH.read_text())
    except FileNotFoundError:
        logger.error("Insurance universe file not found at %s", UNIVERSE_PATH)
        return {"companies": []}
    except json.JSONDecodeError as e:
        logger.error("Insurance universe JSON malformed: %s", e)
        return {"companies": []}


def get_companies() -> list[dict]:
    return load_universe().get("companies", [])


def find_company(ticker: str) -> dict | None:
    t = ticker.upper().strip()
    for c in get_companies():
        if c.get("ticker", "").upper() == t:
            return c
    return None


# ---------------------------------------------------------------------------
# Sector dashboard (pure-Python aggregation; no LLM)
# ---------------------------------------------------------------------------

def _hard_soft_signal(avg_cr: float | None) -> tuple[str, str]:
    """Translate an aggregate combined ratio into a market-cycle signal.

    Below ~92% suggests a HARD market for buyers (insurers earning excess
    profit). Above 100% is a SOFT market — too much capacity chasing too
    few premiums; insurers losing money on underwriting.
    """
    if avg_cr is None:
        return "UNKNOWN", "Insufficient data."
    if avg_cr < 88:
        return "HARD", "Insurers earning strong underwriting profit; pricing power intact. Cycle peak risk grows from here."
    if avg_cr < 95:
        return "FIRM", "Healthy underwriting margins; cycle remains constructive."
    if avg_cr < 100:
        return "TRANSITIONAL", "Margins compressing; cycle softening. Watch reserve releases for true earnings quality."
    return "SOFT", "Underwriting losses; insurers relying on investment income only. Pricing discipline likely to return."


def get_sector_dashboard() -> dict:
    """Aggregate the universe into sector-level signals.

    Computes:
      - Average combined ratio overall and by type
      - Hard/soft market classification
      - Best-in-class leaderboard
      - Macro tilts that hit insurance hardest (rates, HY spread)
    """
    if "sector" in _cache:
        return _cache["sector"]

    companies = get_companies()
    if not companies:
        return {"error": "Universe is empty."}

    crs = [c.get("combined_ratio_latest") for c in companies if c.get("combined_ratio_latest") is not None]
    avg_cr = round(sum(crs) / len(crs), 1) if crs else None
    median_cr = round(sorted(crs)[len(crs) // 2], 1) if crs else None
    best_cr = min(crs) if crs else None
    worst_cr = max(crs) if crs else None

    by_type: dict[str, list[float]] = {}
    for c in companies:
        cr = c.get("combined_ratio_latest")
        if cr is not None:
            by_type.setdefault(c.get("type", "Other"), []).append(cr)

    type_avgs = {
        t: {"avg_cr": round(sum(v) / len(v), 1), "n": len(v)}
        for t, v in by_type.items()
    }

    cycle_signal, cycle_description = _hard_soft_signal(avg_cr)

    leaderboard = sorted(
        [c for c in companies if c.get("combined_ratio_latest") is not None],
        key=lambda c: c["combined_ratio_latest"],
    )

    result = {
        "as_of": date.today().isoformat(),
        "n_companies": len(companies),
        "avg_combined_ratio": avg_cr,
        "median_combined_ratio": median_cr,
        "best_combined_ratio": best_cr,
        "worst_combined_ratio": worst_cr,
        "cycle_signal": cycle_signal,
        "cycle_description": cycle_description,
        "by_type": type_avgs,
        "leaderboard": [
            {
                "name": c.get("name"),
                "ticker": c.get("ticker"),
                "country": c.get("country"),
                "type": c.get("type"),
                "subtype": c.get("subtype"),
                "combined_ratio": c.get("combined_ratio_latest"),
                "roe": c.get("roe_latest"),
                "notes": c.get("notes"),
            }
            for c in leaderboard
        ],
    }
    _cache["sector"] = result
    return result


async def get_sector_macro_context() -> dict:
    """Macro signals that matter most for insurance: rates, HY spread, regime.

    Insurers earn the spread between investment yield and credited liabilities
    (life) or run float against their bond portfolio (P&C). Rising rates help
    new investment yield but hurt MTM on existing bonds. HY spread widening
    threatens credit-heavy life insurer portfolios.
    """
    try:
        regime, ust_2y, ust_10y, ust_30y = await asyncio.gather(
            get_regime(),
            get_current_yield("US_2Y"),
            get_current_yield("US_10Y"),
            get_current_yield("US_30Y"),
        )
    except Exception as e:
        logger.warning("Insurance macro context failed: %s", e)
        return {"error": str(e)}

    # Insurance-specific tilts driven by current macro
    tilts = []
    hy = regime.get("hy_spread")
    vix = regime.get("vix")
    yield_spread = regime.get("yield_spread")

    if ust_10y is not None and ust_10y >= 4.0:
        tilts.append(
            f"10Y at {ust_10y}% — new investment yields supportive; "
            "expect investment income to keep growing as legacy lower-yield bonds roll off."
        )
    elif ust_10y is not None and ust_10y < 3.0:
        tilts.append(
            f"10Y at {ust_10y}% — depressed reinvestment yields; life insurer "
            "spread compression risk; new business margins may slip."
        )

    if hy is not None and hy >= 5:
        tilts.append(
            f"HY spread at {hy}% (wide) — life insurers with HY-heavy portfolios "
            "face MTM risk; watch credit-sensitive sub-asset allocations."
        )
    elif hy is not None and hy < 3:
        tilts.append(
            f"HY spread at {hy}% (tight) — credit cushion thin; default-cycle risk "
            "if economy turns. Credit insurers (Coface) face elevated claims risk."
        )

    if yield_spread is not None and yield_spread < 0:
        tilts.append(
            f"Yield curve inverted ({yield_spread}%) — life insurer spread squeezes "
            "and recession risk both rise. Watch reserve adequacy in workers' comp & D&O."
        )

    if vix is not None and vix >= 25:
        tilts.append(
            f"VIX {vix} (elevated) — equity portfolio MTM volatility; insurers with "
            "large equity holdings (Berkshire, Fairfax, MKL) see book-value swings."
        )

    return {
        "regime": regime.get("regime"),
        "vix": vix,
        "hy_spread": hy,
        "yield_curve_2y10y": yield_spread,
        "ust_2y": ust_2y,
        "ust_10y": ust_10y,
        "ust_30y": ust_30y,
        "insurance_tilts": tilts,
    }


# ---------------------------------------------------------------------------
# Educational checklist (what to look for when analyzing insurers)
# ---------------------------------------------------------------------------

CHECKLIST = {
    "_intro": (
        "Insurance is a fundamentally different business from industrials or tech. "
        "P/E and revenue growth — the metrics most retail dashboards lead with — "
        "are the WORST way to value an insurer. The right framework starts with "
        "underwriting profitability (combined ratio), book value compounding, "
        "and the cost of float. Use this checklist before forming any view."
    ),
    "categories": [
        {
            "title": "Underwriting Profitability (P&C / Reinsurance)",
            "items": [
                {"metric": "Combined Ratio", "target": "<95% sustained; <90% best-in-class", "why": "Single most important number. CR = (Losses + Expenses) / Premiums. Below 100% means policies are profitable BEFORE investment income."},
                {"metric": "Loss Ratio", "target": "trend stable or improving", "why": "Rising loss ratio without a CAT explanation = pricing inadequate or claims inflation."},
                {"metric": "Expense Ratio", "target": "stable or shrinking", "why": "Cost discipline. Direct distribution (Progressive, Admiral) typically beats agency on this."},
                {"metric": "Reserve Development", "target": "favorable (releases) over time", "why": "Adverse development = past management under-reserved to flatter earnings. Repeated adverse development is a red flag."},
                {"metric": "Catastrophe Load", "target": "consistent with stated PML", "why": "Hurricanes, wildfires, floods. Insurers with concentrated geographic exposure (FL, CA) carry tail risk."},
                {"metric": "Net Premium Written growth", "target": "in line with rate increases at renewal", "why": "Volume growth + rate increases = real top-line. Volume growth at flat/declining rates = chasing market share at peril."},
            ],
        },
        {
            "title": "Capital & Compounding",
            "items": [
                {"metric": "Book Value per Share growth", "target": "10%+ CAGR through cycle", "why": "The Berkshire metric. EPS lies for insurers (CAT noise); book value compounding is the true measure."},
                {"metric": "ROE on average book", "target": "12%+ through cycle; 18%+ best-in-class", "why": "Insurance is a leveraged ROE business. Lower than 12% sustained = capital is being misallocated."},
                {"metric": "Float per share + cost of float", "target": "growing; cost <0% (sub-100% CR)", "why": "Float is policyholder money insurers invest until claims pay out. Sub-100% CR makes that float interest-FREE leverage. Above 100% it costs money."},
                {"metric": "Buyback yield + dividend yield", "target": "combined 4%+", "why": "Mature insurers should return excess capital. Watch for buybacks at premium to book — value-destroying."},
                {"metric": "Solvency ratio", "target": "Solvency II 180%+ (EU); RBC 400%+ (US)", "why": "Regulatory cushion. Below threshold = forced action. Far above = potential excess capital return."},
            ],
        },
        {
            "title": "Investment Portfolio (the float deployment)",
            "items": [
                {"metric": "Portfolio yield", "target": "rising as legacy bonds roll", "why": "Bond duration determines how fast portfolio yield catches the new-issue yield curve."},
                {"metric": "Credit quality mix", "target": "investment-grade dominant", "why": "Life insurers reaching for HY yield in low-rate eras carry default-cycle tail risk."},
                {"metric": "Equity exposure", "target": "explicit and bounded", "why": "Berkshire, Fairfax, Markel run material equity portfolios — book value swings with markets. Most others run ~5-10%."},
                {"metric": "Duration vs liabilities", "target": "matched (life); short (P&C)", "why": "ALM mismatch = rate-shock vulnerability. Life insurers want long duration to match long-tail liabilities."},
            ],
        },
        {
            "title": "Cycle & Macro",
            "items": [
                {"metric": "Hard vs Soft market", "target": "buy late-soft / early-hard", "why": "Insurance is a discipline cycle. Hard markets (insurer pricing power) follow soft markets (capacity glut). Sub-90% CR aggregate = late hard, peak risk."},
                {"metric": "10Y Treasury yield direction", "target": "rising favors P&C; complicated for life", "why": "Rising = better new-issue yields, MTM hits to existing bonds. Magnitude depends on portfolio duration."},
                {"metric": "HY credit spread", "target": "monitor for life insurers", "why": "Life insurers' yield-reach into HY/private credit is often the hidden risk. Spread widening hits MTM and capital."},
                {"metric": "Yield curve shape", "target": "steep favors life insurers", "why": "Life insurers earn the spread between long-duration assets and shorter-duration liabilities/credited rates. Inversion squeezes."},
            ],
        },
        {
            "title": "Red Flags",
            "items": [
                {"metric": "Repeated adverse reserve development", "target": "AVOID", "why": "Management quality issue. Past earnings were illusory — they will keep being illusory."},
                {"metric": "CR > 100% for >2 years", "target": "AVOID unless turnaround thesis", "why": "Persistent underwriting losses = either bad pricing discipline or structurally unprofitable book."},
                {"metric": "Aggressive M&A near cycle top", "target": "RED FLAG", "why": "Acquired books usually have hidden reserve issues. Cycle-top acquisitions = paying soft-market prices for hard-market troubles."},
                {"metric": "Heavy reach into private credit / illiquids", "target": "QUESTION", "why": "Yield enhancement that may unwind in a stress event. Apollo/Athene-style structures need extra scrutiny."},
                {"metric": "Buybacks above book value", "target": "QUESTION", "why": "Insurance buybacks are accretive to BVPS only when done below book. Above book = capital destruction."},
            ],
        },
    ],
}


def get_checklist() -> dict:
    return CHECKLIST


# ---------------------------------------------------------------------------
# Metric refresh (web research → LLM extraction → atomic JSON write)
# ---------------------------------------------------------------------------

_universe_write_lock = asyncio.Lock()

REFRESH_SCHEMA = {
    "type": "object",
    "properties": {
        "combined_ratio_latest": {"type": ["number", "null"]},
        "combined_ratio_period": {"type": ["string", "null"]},
        "combined_ratio_adjusted": {"type": ["number", "null"]},
        "roe_latest": {"type": ["number", "null"]},
        "extraction_confidence": {"type": "string", "enum": ["HIGH", "MEDIUM", "LOW", "NONE"]},
        "notes_update": {"type": "string"},
    },
    "required": ["combined_ratio_latest", "extraction_confidence"],
}


def _refresh_queries(company: dict) -> list[str]:
    name = company["name"]
    ticker = company.get("ticker", "")
    queries = [
        f'"{name}" combined ratio latest annual report',
        f'"{name}" {ticker} FY combined ratio results',
        f'"{name}" Q4 OR full year combined ratio',
    ]
    if company.get("type") == "P&C":
        queries.append(f'"{name}" underwriting profit combined ratio ROE')
    if company.get("type") in ("Reinsurance", "Composite"):
        queries.append(f'"{name}" underwriting result combined ratio')
    return queries


REFRESH_PROMPT_TEMPLATE = """You are extracting one specific data point: the latest reported \
combined ratio (and ROE if available) for an insurance company.

Company: {name} ({ticker})
Type: {type}{subtype}

Rules:
- Combined ratio is reported as a percentage (e.g. 87.4 means 87.4%). NEVER invert it.
- Sub-100 = underwriting profit. Above 100 = underwriting loss.
- Use the MOST RECENT period reported. Prefer FY over Q. State the period (e.g. "FY 2024", "Q3 2025").
- ROE on average book equity. Annualized.
- "extraction_confidence" must be:
   HIGH if multiple sources agree on a clearly-stated number with the period named
   MEDIUM if one source has it but period is ambiguous, or sources differ slightly
   LOW if a number is implied/derived rather than stated, or sources are stale
   NONE if no usable number was found in the page text — in that case set combined_ratio_latest to null
- If you only find an "adjusted" or "underlying" combined ratio, put it in combined_ratio_adjusted.
- "notes_update" should be 1-2 sentences with the new factual context (cycle/period/anything material). \
Do not editorialize.

Web page content:

{combined_text}

Respond with JSON only matching the schema."""


async def _llm_extract_metrics(company: dict, page_texts: list[str]) -> dict | None:
    if not page_texts:
        return None
    combined_text = "\n\n---\n\n".join(page_texts)[:18000]
    prompt = REFRESH_PROMPT_TEMPLATE.format(
        name=company.get("name", "?"),
        ticker=company.get("ticker", "?"),
        type=company.get("type", "?"),
        subtype=f" / {company['subtype']}" if company.get("subtype") else "",
        combined_text=combined_text,
    )
    raw = await _ollama_call_bounded(
        prompt, num_predict=512, temperature=0.0, timeout=120.0,
        num_ctx=32768, json_schema=REFRESH_SCHEMA,
    )
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        logger.warning("Refresh extraction parse failed for %s: %s", company.get("name"), e)
        return None


def _atomic_write_universe(doc: dict) -> None:
    """Write the universe JSON atomically (temp + rename)."""
    tmp = UNIVERSE_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, indent=2, default=str))
    tmp.replace(UNIVERSE_PATH)


def _invalidate_caches() -> None:
    _cache.pop("sector", None)


async def refresh_company_metrics(ticker: str) -> dict:
    """Refresh CR/ROE for one company by running focused web research and
    extracting structured fields with the LLM. Atomically updates the JSON file.

    Returns {ok, ticker, company, before, after, sources, error}.
    """
    company = find_company(ticker)
    if not company:
        return {"ok": False, "ticker": ticker, "error": "Not in universe."}

    queries = _refresh_queries(company)
    try:
        page_texts, sources = await _search_and_fetch(queries, max_pages=5)
    except Exception as e:
        logger.warning("Refresh search failed for %s: %s", ticker, e)
        return {"ok": False, "ticker": ticker, "error": f"Search failed: {e}"}

    extracted = await _llm_extract_metrics(company, page_texts)
    if not extracted:
        return {
            "ok": False, "ticker": ticker,
            "error": "No usable extraction from web research.",
            "sources": sources,
        }

    confidence = extracted.get("extraction_confidence", "NONE")
    new_cr = extracted.get("combined_ratio_latest")
    new_cr_adj = extracted.get("combined_ratio_adjusted")
    new_roe = extracted.get("roe_latest")
    period = extracted.get("combined_ratio_period")
    notes_upd = extracted.get("notes_update", "")

    if confidence == "NONE" or new_cr is None:
        return {
            "ok": False, "ticker": ticker,
            "error": "Extraction confidence NONE — keeping existing values.",
            "sources": sources,
            "extracted": extracted,
        }

    # Sanity bounds — anything outside plausible insurance CR range is rejected
    if not (40 <= new_cr <= 200):
        return {
            "ok": False, "ticker": ticker,
            "error": f"Implausible combined ratio extracted: {new_cr}. Rejected.",
            "sources": sources,
            "extracted": extracted,
        }

    # Atomic update of the JSON document
    async with _universe_write_lock:
        doc = load_universe()
        before = None
        for entry in doc.get("companies", []):
            if entry.get("ticker", "").upper() == ticker.upper():
                before = {
                    "combined_ratio_latest": entry.get("combined_ratio_latest"),
                    "combined_ratio_adjusted": entry.get("combined_ratio_adjusted"),
                    "roe_latest": entry.get("roe_latest"),
                    "last_refreshed_at": entry.get("last_refreshed_at"),
                }
                entry["combined_ratio_latest"] = round(new_cr, 2)
                if new_cr_adj is not None and 40 <= new_cr_adj <= 200:
                    entry["combined_ratio_adjusted"] = round(new_cr_adj, 2)
                if new_roe is not None and -50 <= new_roe <= 100:
                    entry["roe_latest"] = round(new_roe, 2)
                if period:
                    entry["combined_ratio_period"] = period
                if notes_upd:
                    # Append to existing notes rather than overwriting curated context
                    base_notes = (entry.get("notes") or "").split(" || refresh:")[0].strip()
                    entry["notes"] = f"{base_notes} || refresh: {notes_upd}".strip()
                entry["last_refreshed_at"] = date.today().isoformat()
                entry["last_refresh_confidence"] = confidence
                entry["last_refresh_sources"] = sources[:5]
                after = {k: entry.get(k) for k in (
                    "combined_ratio_latest", "combined_ratio_adjusted",
                    "roe_latest", "combined_ratio_period",
                    "last_refreshed_at", "last_refresh_confidence",
                )}
                break
        else:
            return {"ok": False, "ticker": ticker, "error": "Ticker vanished from universe."}

        _atomic_write_universe(doc)
        _invalidate_caches()

    return {
        "ok": True,
        "ticker": ticker,
        "company": company.get("name"),
        "before": before,
        "after": after,
        "sources": sources,
        "confidence": confidence,
    }


async def refresh_all_metrics() -> dict:
    """Refresh every company in parallel. Bounded by the Ollama semaphore.

    Returns {results: [...], n_ok, n_failed, date}.
    """
    companies = get_companies()
    tickers = [c.get("ticker") for c in companies if c.get("ticker")]
    if not tickers:
        return {"results": [], "n_ok": 0, "n_failed": 0}

    results = await asyncio.gather(
        *[refresh_company_metrics(t) for t in tickers],
        return_exceptions=True,
    )
    serializable: list[dict] = []
    for r in results:
        if isinstance(r, Exception):
            serializable.append({"ok": False, "error": str(r)})
        else:
            serializable.append(r)
    n_ok = sum(1 for r in serializable if r.get("ok"))
    return {
        "results": serializable,
        "n_ok": n_ok,
        "n_failed": len(serializable) - n_ok,
        "date": date.today().isoformat(),
    }


# ---------------------------------------------------------------------------
# Per-company AI analysis (insurance-specific schema)
# ---------------------------------------------------------------------------

INSURANCE_SCHEMA = {
    "type": "object",
    "properties": {
        "company": {"type": "string"},
        "thesis_summary": {"type": "string"},
        "underwriting_quality": {"type": "string"},
        "combined_ratio_analysis": {"type": "string"},
        "reserve_development": {"type": "string"},
        "growth_quality": {"type": "string"},
        "capital_compounding": {"type": "string"},
        "investment_portfolio": {"type": "string"},
        "float_economics": {"type": "string"},
        "cycle_positioning": {"type": "string"},
        "macro_sensitivity": {"type": "string"},
        "competitive_moat": {"type": "string"},
        "management_quality": {"type": "string"},
        "key_risks": {"type": "array", "items": {"type": "string"}},
        "valuation": {"type": "string"},
        "verdict": {"type": "string", "enum": ["BUY", "HOLD", "AVOID"]},
        "conviction": {"type": "string", "enum": ["LOW", "MEDIUM", "HIGH"]},
        "verdict_reasoning": {"type": "string"},
    },
    "required": [
        "company", "thesis_summary", "underwriting_quality", "combined_ratio_analysis",
        "growth_quality", "capital_compounding", "cycle_positioning", "competitive_moat",
        "key_risks", "valuation", "verdict", "conviction", "verdict_reasoning",
    ],
}


INSURANCE_SYSTEM_PROMPT = """You are an insurance equity analyst. Your job is to value insurance \
companies on the metrics that actually matter — NOT P/E and revenue growth.

## ANALYTICAL FRAMEWORK

**Combined Ratio is the single most important metric.** Below 100% = underwriting profit. \
Below 95% = healthy. Below 90% = exceptional. Above 100% = losing money on policies, \
relying entirely on investment income. A multi-year trend matters more than any single year.

**Book Value per Share growth replaces EPS** as the primary earnings measure. CAT events \
distort EPS quarterly but BVPS compounds through-cycle. Compounders grow BVPS at 10%+ CAGR.

**ROE on average book** must be assessed through-cycle. Insurance is a leveraged ROE business. \
12% sustained = adequate. 18%+ = best-in-class (Admiral, Progressive).

**Float economics (Buffett framework)**: float is policyholder money invested until claims \
pay out. Sub-100% CR means the float is FREE LEVERAGE. Above 100% it has a cost. Track:
  - Float per share (growing or shrinking?)
  - Cost of float (from CR)
  - Investment yield ON the float

**Reserve Development** reveals management quality. Favorable development (prior reserves \
released as redundant) = conservative. Adverse development = past under-reserving to flatter \
earnings. Repeated adverse development is a hard AVOID signal.

**Cycle Positioning**: Insurance is a discipline cycle. Hard markets (sub-95% CR aggregate, \
pricing power) follow soft markets (CR > 100%, capacity glut). Late in a hard cycle, \
capacity floods in chasing returns and pricing breaks. Buy late-soft / early-hard.

## OUTPUT RULES

- Cite specific numbers. "Combined ratio improving" without the figures is useless.
- Distinguish current-period vs through-cycle. A single great quarter is meaningless.
- Treat seeded combined ratio in the data block as a starting fact — confirm or update \
  using research findings.
- For non-EDGAR filers (most non-US names), the only data source is the curated note + \
  web research. Acknowledge data gaps honestly rather than inventing numbers.
- Apply the insurance-specific macro tilts provided.
- Verdict must reflect: (CR sustainability) + (BVPS compounding) + (capital discipline) + \
  (cycle positioning). NOT P/E or top-line growth.
"""


async def _analyze_insurance_company(
    company: dict,
    research_brief: str,
    edgar_summary: str,
    macro_context: dict,
) -> dict | None:
    name = company.get("name", "?")
    ticker = company.get("ticker", "")
    seeded_metrics = []
    for k in ("combined_ratio_latest", "combined_ratio_adjusted", "roe_latest"):
        v = company.get(k)
        if v is not None:
            seeded_metrics.append(f"  {k}: {v}")
    seeded_str = "\n".join(seeded_metrics) if seeded_metrics else "  (none)"

    macro_lines = [
        f"Regime: {macro_context.get('regime', '?')}",
        f"VIX: {macro_context.get('vix', '?')}",
        f"HY Spread: {macro_context.get('hy_spread', '?')}%",
        f"US 2Y/10Y/30Y: {macro_context.get('ust_2y')}/{macro_context.get('ust_10y')}/{macro_context.get('ust_30y')}",
    ]
    tilts = macro_context.get("insurance_tilts", [])
    macro_block = "\n".join(macro_lines)
    if tilts:
        macro_block += "\n\nInsurance-specific macro tilts:\n" + "\n".join(f"  - {t}" for t in tilts)

    edgar_block = ""
    if edgar_summary:
        edgar_block = f"\n\n===== SEC EDGAR FILINGS =====\n{edgar_summary[:18000]}\n===== END =====\n"

    prompt = f"""{INSURANCE_SYSTEM_PROMPT}

===== COMPANY METADATA =====
Name: {name}
Ticker: {ticker} ({company.get('exchange', '?')})
Country: {company.get('country', '?')}
Type: {company.get('type', '?')}{' / ' + company['subtype'] if company.get('subtype') else ''}
Curated notes: {company.get('notes', '')}

Seeded metrics (starting facts to confirm/update from research):
{seeded_str}

===== MACRO CONTEXT =====
{macro_block}
{edgar_block}
===== WEB RESEARCH BRIEF =====
{research_brief[:14000]}
===== END DATA =====

Produce the structured insurance analysis JSON."""

    raw = await _ollama_call_bounded(
        prompt,
        num_predict=5120,
        temperature=0.2,
        timeout=600.0,
        num_ctx=32768,
        json_schema=INSURANCE_SCHEMA,
    )
    if not raw:
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        logger.warning("Insurance schema parse failed for %s: %s", name, e)
        return {"company": name, "raw": raw, "parse_error": True}


def _flatten_research(research: dict | None) -> str:
    if not research:
        return "No web research available."
    lenses = research.get("lenses") or []
    parts: list[str] = []
    for lens in lenses:
        summary = lens.get("summary", "")
        if summary and "No data found" not in summary and "Research failed" not in summary:
            parts.append(f"[{lens.get('label', '?')}]\n{summary}")
    sources = research.get("sources") or []
    out = "\n\n".join(parts) if parts else "No usable research."
    if sources:
        out += "\n\nSources: " + ", ".join(sources[:8])
    return out


async def analyze_insurance_company(ticker: str) -> dict:
    """End-to-end analysis for one insurance company.

    Pipeline:
      1. Lookup company in curated universe
      2. Web research (always)
      3. EDGAR filings (only if edgar_eligible)
      4. Macro context with insurance tilts
      5. Insurance-schema AI analysis
    """
    cache_key = f"insurance_analysis_{ticker.upper()}"
    if cache_key in _analysis_cache:
        return _analysis_cache[cache_key]

    company = find_company(ticker)
    if not company:
        return {"error": f"Ticker {ticker!r} not found in insurance universe."}

    name = company["name"]
    edgar_eligible = company.get("edgar_eligible", False)

    logger.info("Insurance analysis: %s (%s) — EDGAR=%s", name, ticker, edgar_eligible)

    # Parallel data gather
    research_task = research_company(name)
    macro_task = get_sector_macro_context()
    edgar_task = (
        summarize_company_filings(name) if edgar_eligible else _none_coro()
    )
    research, macro_context, edgar = await asyncio.gather(
        research_task, macro_task, edgar_task,
    )

    research_brief = _flatten_research(research)

    edgar_summary = ""
    edgar_filings_meta: dict | None = None
    if edgar and not edgar.get("error") and edgar.get("filings"):
        parts: list[str] = []
        for f in edgar.get("filings", []):
            if f.get("summary"):
                parts.append(f"--- {f['form']} (filed {f['date']}) ---\n{f['summary']}")
        if edgar.get("trend_analysis"):
            parts.append("--- QUARTERLY TREND ---\n" + edgar["trend_analysis"])
        edgar_summary = "\n\n".join(parts)
        edgar_filings_meta = {
            "filing_count": edgar.get("filing_count", {}),
            "filings": [
                {"form": f["form"], "date": f["date"], "url": f.get("url", "")}
                for f in edgar.get("filings", [])
            ],
            "trend_analysis": edgar.get("trend_analysis", ""),
        }

    analysis = await _analyze_insurance_company(
        company, research_brief, edgar_summary, macro_context,
    )

    result = {
        "company": company,
        "analysis": analysis,
        "macro_context": macro_context,
        "edgar_filings": edgar_filings_meta,
        "edgar_used": bool(edgar_summary),
        "research_sources": (research or {}).get("sources", [])[:8] if isinstance(research, dict) else [],
        "model": settings.ollama_model,
        "date": date.today().isoformat(),
    }
    _analysis_cache[cache_key] = result
    return result


async def _none_coro() -> dict:
    return {}
