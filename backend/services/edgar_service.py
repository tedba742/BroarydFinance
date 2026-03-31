"""
SEC EDGAR Service — free, no API key.

Fetches 10-K and 10-Q filing text for US-listed companies.
EDGAR requires User-Agent with contact email in headers.

Flow: company name → search EDGAR → get CIK → fetch recent filings → extract text.
"""
import asyncio
import logging
import re
from html.parser import HTMLParser

import httpx
from cachetools import TTLCache

from config import settings

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=32, ttl=settings.cache_ttl_fundamentals)
_cik_cache: TTLCache = TTLCache(maxsize=200, ttl=86400)  # CIK lookups cached 24h

# SEC requires User-Agent with company/app name and contact email
HEADERS = {
    "User-Agent": "BroarydFinance/1.0 (investment-research-tool)",
    "Accept-Encoding": "gzip, deflate",
}

EDGAR_SEARCH = "https://efts.sec.gov/LATEST/search-index"
EDGAR_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
EDGAR_ARCHIVES = "https://www.sec.gov/Archives/edgar/data"
COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


# ---------------------------------------------------------------------------
# HTML text extraction (reuse pattern from web_research_service)
# ---------------------------------------------------------------------------

class _HTMLTextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self._text: list[str] = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "footer", "header", "noscript", "ix:nonfraction", "ix:nonnumeric"):
            self._skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "header", "noscript", "ix:nonfraction", "ix:nonnumeric"):
            self._skip = False

    def handle_data(self, data):
        if not self._skip:
            stripped = data.strip()
            if stripped:
                self._text.append(stripped)

    def get_text(self) -> str:
        return "\n".join(self._text)


def _html_to_text(html: str) -> str:
    extractor = _HTMLTextExtractor()
    try:
        extractor.feed(html)
    except Exception:
        pass
    return extractor.get_text()


# ---------------------------------------------------------------------------
# CIK lookup
# ---------------------------------------------------------------------------

async def _find_cik(company_name: str) -> str | None:
    """Find SEC CIK number for a company by name search."""
    cache_key = f"cik_{company_name.lower()}"
    if cache_key in _cik_cache:
        return _cik_cache[cache_key]

    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
            # Use EDGAR full-text search
            r = await c.get(
                "https://efts.sec.gov/LATEST/search-index",
                params={
                    "q": f'"{company_name}"',
                    "forms": "10-K,10-Q",
                    "dateRange": "custom",
                    "startdt": "2024-01-01",
                },
            )
            if r.status_code == 200:
                data = r.json()
                hits = data.get("hits", {}).get("hits", [])
                if hits:
                    # Extract CIK from first hit
                    source = hits[0].get("_source", {})
                    entity_name = source.get("entity_name", "")
                    cik = source.get("entity_id")
                    if cik:
                        _cik_cache[cache_key] = str(cik)
                        logger.info("Found CIK %s for %s (%s)", cik, company_name, entity_name)
                        return str(cik)

            # Fallback: try company_tickers.json
            r2 = await c.get(COMPANY_TICKERS_URL)
            if r2.status_code == 200:
                tickers = r2.json()
                name_lower = company_name.lower()
                for entry in tickers.values():
                    if name_lower in entry.get("title", "").lower():
                        cik = str(entry.get("cik_str", ""))
                        if cik:
                            _cik_cache[cache_key] = cik
                            return cik
    except Exception as e:
        logger.warning("CIK lookup failed for %s: %s", company_name, e)

    return None


# ---------------------------------------------------------------------------
# Filing fetching
# ---------------------------------------------------------------------------

async def _get_recent_filings(cik: str, form_types: list[str] = None, max_filings: int = 3) -> list[dict]:
    """Get recent filings list from EDGAR submissions API."""
    if form_types is None:
        form_types = ["10-K", "10-Q"]

    padded_cik = cik.zfill(10)
    url = EDGAR_SUBMISSIONS.format(cik=padded_cik)

    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
            r = await c.get(url)
            if r.status_code != 200:
                return []

            data = r.json()
            recent = data.get("filings", {}).get("recent", {})
            forms = recent.get("form", [])
            dates = recent.get("filingDate", [])
            accessions = recent.get("accessionNumber", [])
            primary_docs = recent.get("primaryDocument", [])

            filings = []
            for i, form in enumerate(forms):
                if form in form_types and i < len(dates) and i < len(accessions):
                    acc_no = accessions[i].replace("-", "")
                    doc = primary_docs[i] if i < len(primary_docs) else ""
                    filings.append({
                        "form": form,
                        "date": dates[i],
                        "accession": accessions[i],
                        "url": f"{EDGAR_ARCHIVES}/{cik}/{acc_no}/{doc}" if doc else None,
                    })
                    if len(filings) >= max_filings:
                        break

            return filings
    except Exception as e:
        logger.warning("Failed to get filings for CIK %s: %s", cik, e)
        return []


async def _fetch_filing_text(url: str, max_chars: int = 15000) -> str:
    """Fetch and extract text from an EDGAR filing document."""
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=20.0, follow_redirects=True) as c:
            r = await c.get(url)
            if r.status_code != 200:
                return ""

            text = _html_to_text(r.text)
            # Clean up common EDGAR formatting artifacts
            text = re.sub(r'\n{3,}', '\n\n', text)
            text = re.sub(r'[ \t]{4,}', ' ', text)
            return text[:max_chars]
    except Exception as e:
        logger.warning("Failed to fetch filing from %s: %s", url, e)
        return ""


# ---------------------------------------------------------------------------
# Main API
# ---------------------------------------------------------------------------

async def get_company_filings(company_name: str) -> dict:
    """Get recent SEC filings for a company.

    Returns {company, cik, filings: [{form, date, summary}], error}.
    """
    cache_key = f"edgar_{company_name}"
    if cache_key in _cache:
        return _cache[cache_key]

    cik = await _find_cik(company_name)
    if not cik:
        return {
            "company": company_name,
            "cik": None,
            "filings": [],
            "error": "Company not found in SEC EDGAR. May not be US-listed.",
        }

    filings = await _get_recent_filings(cik, max_filings=2)
    if not filings:
        return {
            "company": company_name,
            "cik": cik,
            "filings": [],
            "error": "No recent 10-K/10-Q filings found.",
        }

    # Fetch text for each filing (sequential to be respectful to SEC servers)
    results = []
    for f in filings:
        if f.get("url"):
            text = await _fetch_filing_text(f["url"])
            results.append({
                "form": f["form"],
                "date": f["date"],
                "url": f["url"],
                "text_preview": text[:10000] if text else "Could not extract text.",
                "text_length": len(text),
            })
            await asyncio.sleep(0.5)  # Rate limit: be kind to SEC

    result = {
        "company": company_name,
        "cik": cik,
        "filings": results,
        "error": None,
    }
    _cache[cache_key] = result
    return result


async def get_filings_for_companies(company_names: list[str]) -> list[dict]:
    """Get filings for multiple companies (sequential to respect rate limits)."""
    results = []
    for name in company_names:
        results.append(await get_company_filings(name))
        await asyncio.sleep(0.3)
    return results
