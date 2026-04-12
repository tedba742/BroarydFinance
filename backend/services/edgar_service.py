"""
SEC EDGAR Service — free, no API key.

Fetches 10-K (annual) and 10-Q (quarterly) filing text for US-listed companies.
EDGAR requires User-Agent with contact email in headers.

Strategy: fetch last 4 quarterly reports (10-Q) + most recent annual report (10-K)
to give the AI model a full picture of quarterly trends and the annual overview.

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

EDGAR_SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik}.json"
EDGAR_ARCHIVES = "https://www.sec.gov/Archives/edgar/data"
COMPANY_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"


# ---------------------------------------------------------------------------
# HTML text extraction
# ---------------------------------------------------------------------------

class _HTMLTextExtractor(HTMLParser):
    """Extract text from EDGAR HTML/iXBRL filings.

    CRITICAL: Do NOT skip ix:nonfraction / ix:nonnumeric tags — these are
    iXBRL wrappers around ALL financial numbers in modern SEC filings.
    Skipping them strips every revenue, EPS, margin, and cash flow figure.
    """
    _SKIP_TAGS = frozenset({"script", "style", "noscript"})

    def __init__(self):
        super().__init__()
        self._text: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        # Normalize tag (HTMLParser lowercases, but ix: prefix is kept)
        base = tag.split(":")[-1] if ":" in tag else tag
        if base in self._SKIP_TAGS or tag in self._SKIP_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag):
        base = tag.split(":")[-1] if ":" in tag else tag
        if base in self._SKIP_TAGS or tag in self._SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)

    def handle_data(self, data):
        if self._skip_depth == 0:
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
# Key section extraction — pull the most valuable parts of filings
# ---------------------------------------------------------------------------

# 10-K key sections: Item 7 (MD&A), Item 1A (Risk Factors), Item 8 (Financial Statements)
# 10-Q key sections: Item 2 (MD&A), Item 1A (Risk Factors), Item 1 (Financial Statements)
_SECTION_PATTERNS_10K = [
    # MD&A is the most valuable section
    # Handles: "Management's Discussion", "Management Discussion", "Management's Discussion"
    (r"(?i)item\s*7[.\s\-—:]*management.?s?\s+discussion\s+and\s+analysis",
     r"(?i)item\s*(?:7a|8)[.\s\-—:]"),
    # Risk factors
    (r"(?i)item\s*1a[.\s\-—:]*risk\s+factors",
     r"(?i)item\s*(?:1b|2)[.\s\-—:]"),
]

_SECTION_PATTERNS_10Q = [
    # MD&A — matches "Management's Discussion" / "Management Discussion"
    (r"(?i)item\s*2[.\s\-—:]*management.?s?\s+discussion\s+and\s+analysis",
     r"(?i)item\s*(?:3|4)[.\s\-—:]"),
    # Financial statements notes/condensed
    (r"(?i)(?:condensed\s+)?consolidated\s+statements?\s+of\s+(?:income|operations|earnings)",
     r"(?i)(?:condensed\s+)?consolidated\s+(?:balance\s+sheets?|statements?\s+of\s+comprehensive)"),
]


def _is_toc_match(text: str, match_start: int) -> bool:
    """Detect if a pattern match is a table-of-contents entry vs actual section.

    ToC entries look like: "Item 2. MD&A 25" or "Item 7. MD&A.....32"
    Real sections are followed by prose paragraphs.
    """
    # Look at the 800 chars AFTER the match header
    after = text[match_start:match_start + 800]
    lines = after.split("\n")

    # Count lines with real prose (>60 chars, contains common English words)
    prose_lines = 0
    for line in lines[1:8]:  # skip the header line itself
        stripped = line.strip()
        if len(stripped) > 60 and re.search(r'(?i)\b(?:the|and|for|our|was|were|this|that|from|with)\b', stripped):
            prose_lines += 1

    return prose_lines < 2


def _extract_section(text: str, start_pat: str, end_pat: str, max_chars: int = 25000) -> str:
    """Extract a section from filing text between start and end patterns.

    Skips table-of-contents matches by finding ALL matches and picking
    the one with substantial prose content (not just page numbers).
    """
    matches = list(re.finditer(start_pat, text))
    if not matches:
        return ""

    # Try matches in order — skip ToC entries, prefer real sections
    candidates = []
    for match in matches:
        begin = match.start()
        if _is_toc_match(text, begin) and len(matches) > 1:
            continue

        end_match = re.search(end_pat, text[begin + 300:])
        if end_match:
            end = begin + 300 + end_match.start()
        else:
            end = begin + max_chars
        section = text[begin:min(end, begin + max_chars)].strip()
        if len(section) > 500:
            candidates.append(section)

    if candidates:
        # Prefer the longest candidate (actual section, not ToC snippet)
        return max(candidates, key=len)

    # Fallback: use the last match (furthest from ToC, most likely real section)
    begin = matches[-1].start()
    end_match = re.search(end_pat, text[begin + 300:])
    if end_match:
        end = begin + 300 + end_match.start()
    else:
        end = begin + max_chars
    return text[begin:min(end, begin + max_chars)].strip()


def _extract_key_sections(text: str, form_type: str) -> str:
    """Extract the most valuable sections from a filing.

    Returns concatenated key sections, or falls back to the densest chunk
    of text if section headers aren't found (common with iXBRL filings).
    """
    patterns = _SECTION_PATTERNS_10K if form_type == "10-K" else _SECTION_PATTERNS_10Q
    sections = []
    for start_pat, end_pat in patterns:
        section = _extract_section(text, start_pat, end_pat)
        if section and len(section) > 500:
            sections.append(section)

    if sections:
        combined = "\n\n---\n\n".join(sections)
        return combined[:45000]

    # Fallback: find the densest chunk of financial text.
    # Skip the table of contents / cover page (usually first 5-15% of filing).
    # Look for the first occurrence of financial keywords to find where real
    # content starts.
    financial_markers = [
        r"(?i)revenue[s]?\s+(?:was|were|increased|decreased|of\s+\$)",
        r"(?i)net\s+(?:income|loss|earnings)\s+(?:was|were|of\s+\$|attributable)",
        r"(?i)total\s+(?:net\s+)?revenue[s]?\s",
        r"(?i)results\s+of\s+operations",
        r"(?i)the\s+following\s+(?:table|discussion)",
        r"(?i)compared\s+to\s+(?:the\s+)?(?:prior|same|previous)",
    ]
    best_start = len(text) // 5  # default: skip first 20%
    for marker in financial_markers:
        m = re.search(marker, text)
        if m and m.start() > 1000:  # skip if too early (ToC)
            best_start = max(0, m.start() - 200)  # include some context before
            break

    return text[best_start:best_start + 35000].strip()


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
                    source = hits[0].get("_source", {})
                    cik = source.get("entity_id")
                    if cik:
                        _cik_cache[cache_key] = str(cik)
                        logger.info("Found CIK %s for %s", cik, company_name)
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

async def _get_recent_filings(
    cik: str,
    form_types: list[str] | None = None,
    max_per_type: dict[str, int] | None = None,
) -> list[dict]:
    """Get recent filings list from EDGAR submissions API.

    Args:
        cik: SEC CIK number
        form_types: List of form types to fetch (default: ["10-K", "10-Q"])
        max_per_type: Max filings per type (default: {"10-K": 1, "10-Q": 4})
    """
    if form_types is None:
        form_types = ["10-K", "10-Q"]
    if max_per_type is None:
        max_per_type = {"10-K": 1, "10-Q": 4}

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

            counts: dict[str, int] = {ft: 0 for ft in form_types}
            filings = []

            for i, form in enumerate(forms):
                if form not in form_types:
                    continue
                if counts[form] >= max_per_type.get(form, 2):
                    continue
                if i >= len(dates) or i >= len(accessions):
                    continue

                acc_no = accessions[i].replace("-", "")
                doc = primary_docs[i] if i < len(primary_docs) else ""
                filings.append({
                    "form": form,
                    "date": dates[i],
                    "accession": accessions[i],
                    "url": f"{EDGAR_ARCHIVES}/{cik}/{acc_no}/{doc}" if doc else None,
                })
                counts[form] += 1

                # Stop when we have enough of everything
                if all(counts[ft] >= max_per_type.get(ft, 2) for ft in form_types):
                    break

            return filings
    except Exception as e:
        logger.warning("Failed to get filings for CIK %s: %s", cik, e)
        return []


async def _fetch_filing_text(url: str, max_chars: int = 60000) -> str:
    """Fetch and extract text from an EDGAR filing document."""
    try:
        async with httpx.AsyncClient(
            headers=HEADERS, timeout=30.0, follow_redirects=True
        ) as c:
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

async def get_company_filings(
    company_name: str,
    num_quarters: int = 4,
    num_annual: int = 1,
) -> dict:
    """Get recent SEC filings for a company.

    Fetches the last `num_quarters` 10-Q filings and `num_annual` 10-K filings.
    Extracts key sections (MD&A, risk factors, financials) from each.

    Returns {company, cik, filings: [{form, date, url, key_sections, text_length}], error}.
    """
    cache_key = f"edgar_{company_name}_{num_quarters}_{num_annual}"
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

    filings = await _get_recent_filings(
        cik,
        max_per_type={"10-K": num_annual, "10-Q": num_quarters},
    )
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
        if not f.get("url"):
            continue
        logger.info("Fetching %s filed %s for %s...", f["form"], f["date"], company_name)
        raw_text = await _fetch_filing_text(f["url"])
        if not raw_text:
            results.append({
                "form": f["form"],
                "date": f["date"],
                "url": f["url"],
                "key_sections": "Could not extract text from filing.",
                "text_length": 0,
            })
        else:
            key_text = _extract_key_sections(raw_text, f["form"])
            results.append({
                "form": f["form"],
                "date": f["date"],
                "url": f["url"],
                "key_sections": key_text,
                "text_length": len(raw_text),
            })
        await asyncio.sleep(0.5)  # Rate limit: be kind to SEC

    # Sort: 10-K first, then 10-Q by date descending
    results.sort(key=lambda x: (0 if x["form"] == "10-K" else 1, x["date"]), reverse=False)
    # Actually: 10-K first, then 10-Q oldest to newest (chronological for trend analysis)
    annual = [r for r in results if r["form"] == "10-K"]
    quarterly = sorted([r for r in results if r["form"] == "10-Q"], key=lambda x: x["date"])
    results = annual + quarterly

    result = {
        "company": company_name,
        "cik": cik,
        "filings": results,
        "filing_count": {"10-K": len(annual), "10-Q": len(quarterly)},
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
