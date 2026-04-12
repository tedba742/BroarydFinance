"""
Web Research Service — deep company research via web search + Ollama extraction.

Runs multiple focused research passes per company, the way Druckenmiller/Munger
would analyze a position:
  1. Financials — quarterly results, revenue, margins, cash flow, guidance
  2. News & Catalysts — M&A, products, contracts, management changes, regulatory
  3. Insider & Analyst — insider buying/selling, analyst upgrades/downgrades, targets
  4. Competitive Position — moat, market share, industry trends, competitor moves
  5. Risks — debt, litigation, customer concentration, macro exposure

Flow: DuckDuckGo search → fetch pages → Ollama extraction per lens → combine.
"""
import asyncio
import logging
import re
from html.parser import HTMLParser
from urllib.parse import unquote

import httpx
from cachetools import TTLCache

from config import settings

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=64, ttl=settings.cache_ttl_fundamentals)

OLLAMA_URL = "http://localhost:11434/api/generate"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}
DDG_URL = "https://html.duckduckgo.com/html/"

# ---------------------------------------------------------------------------
# Research lenses — each defines search queries and an extraction prompt
# ---------------------------------------------------------------------------

RESEARCH_LENSES: list[dict] = [
    {
        "name": "financials",
        "label": "Financial Results & Filings",
        "queries": [
            "{company} quarterly report 2025 2026 revenue earnings results",
            "{company} 10-K 10-Q annual report financial results margins cash flow",
        ],
        "prompt": (
            "Extract the latest financial results for {company}:\n"
            "- Revenue (quarterly and/or annual), growth rate vs prior period\n"
            "- Net income / EPS and growth\n"
            "- Operating margin, gross margin, net margin trends\n"
            "- Free cash flow\n"
            "- Debt levels (net debt, debt/equity, interest coverage)\n"
            "- Management guidance or outlook for coming quarters\n"
            "- Any mention of dividend changes, buybacks, or capital returns\n"
            "Only state facts found in the text. Use bullet points. Be specific with numbers and dates."
        ),
    },
    {
        "name": "earnings_calls",
        "label": "Earnings Calls & Management Tone",
        "queries": [
            "{company} earnings call transcript Q4 Q1 2025 2026",
            "{company} CEO CFO guidance outlook conference call",
        ],
        "prompt": (
            "Extract key information from earnings call transcripts for {company}:\n"
            "- Management tone: confident, cautious, defensive, optimistic? Quote exact phrases if possible\n"
            "- Forward guidance: any specific revenue, EPS, or margin targets for next quarter/year\n"
            "- Key topics management emphasized or was asked about repeatedly by analysts\n"
            "- Surprises: anything that differed from prior guidance or analyst expectations\n"
            "- Strategic priorities mentioned by CEO/CFO\n"
            "- Analyst questions that revealed concerns (what were analysts worried about?)\n"
            "Only state facts. Use bullet points. Include dates and speaker names when available."
        ),
    },
    {
        "name": "news",
        "label": "News & Catalysts",
        "queries": [
            "{company} latest news Reuters Bloomberg 2025 2026",
            "{company} acquisition partnership product launch contract",
        ],
        "prompt": (
            "Extract the most important recent news and catalysts for {company}:\n"
            "- M&A activity (acquisitions, divestitures, takeover interest)\n"
            "- New product launches, major contracts, or partnerships\n"
            "- Management changes (CEO, CFO, board)\n"
            "- Regulatory developments, approvals, or setbacks\n"
            "- Restructuring, layoffs, or strategic pivots\n"
            "- Any upcoming events (earnings date, investor day, product reveal)\n"
            "Focus on news from the last 6 months. Use bullet points. Include dates when available."
        ),
    },
    {
        "name": "insider_analyst",
        "label": "Insider & Analyst Activity",
        "queries": [
            "{company} insider buying selling transactions 2025 2026",
            "{company} analyst rating upgrade downgrade price target",
        ],
        "prompt": (
            "Extract insider and analyst activity for {company}:\n"
            "- Insider transactions: who bought/sold, how many shares, at what price, when\n"
            "- Pattern: is there a trend of insider buying or selling?\n"
            "- Analyst ratings: recent upgrades, downgrades, initiations\n"
            "- Consensus rating (buy/hold/sell) and number of analysts\n"
            "- Price targets: average, high, low, and any recent changes\n"
            "- Short interest if mentioned\n"
            "Only state facts. Use bullet points. If no data found, say so explicitly."
        ),
    },
    {
        "name": "competitive",
        "label": "Competitive Position & Industry",
        "queries": [
            "{company} competitive advantage moat market share industry",
            "{company} industry outlook competitors sector trends",
        ],
        "prompt": (
            "Assess the competitive position of {company} based on the text:\n"
            "- Market share and position (leader, challenger, niche?)\n"
            "- Competitive moat: what makes this company hard to replicate? "
            "(brand, scale, switching costs, network effects, IP, regulatory barriers)\n"
            "- Key competitors and how {company} compares\n"
            "- Industry growth trends and tailwinds/headwinds\n"
            "- Pricing power — can the company raise prices without losing customers?\n"
            "- R&D or innovation edge\n"
            "- Fund manager or investor commentary about this company or sector\n"
            "Only state facts. Use bullet points."
        ),
    },
    {
        "name": "alternative_data",
        "label": "Alternative Data Signals",
        "queries": [
            "{company} Google Trends app ranking product reviews 2025 2026",
            "{company} hiring jobs glassdoor employee reviews customer satisfaction",
        ],
        "prompt": (
            "Extract alternative data signals for {company}:\n"
            "- Google Trends: is search interest rising or falling? Any recent spikes?\n"
            "- App store: ranking changes, review scores, download trends (if applicable)\n"
            "- Product reviews: Amazon ratings, customer satisfaction, NPS scores\n"
            "- Hiring signals: is the company expanding or cutting roles? Which departments?\n"
            "- Employee sentiment: Glassdoor rating, common complaints, CEO approval\n"
            "- Web traffic: any mentions of site traffic trends\n"
            "- Supply chain: product availability, lead times, inventory indicators\n"
            "Only state facts found in the text. Use bullet points. Say 'No data found' for missing categories."
        ),
    },
    {
        "name": "social_sentiment",
        "label": "Social & Retail Sentiment",
        "queries": [
            "{company} stock Reddit WallStreetBets investor sentiment 2025 2026",
            "{company} stock Twitter investor opinion bull bear",
        ],
        "prompt": (
            "Extract social media and retail investor sentiment for {company}:\n"
            "- Reddit discussion: what is the retail investor consensus? Bull or bear? Key arguments?\n"
            "- Twitter/X: notable investor or influencer opinions, trending topics\n"
            "- Overall retail sentiment: bullish, bearish, or divided?\n"
            "- Meme stock signals: unusual options activity, short squeeze talk, momentum plays\n"
            "- Contrarian signal: if social sentiment is extremely one-sided, note it\n"
            "IMPORTANT: Weight this data LOW. Social sentiment is noisy and often wrong.\n"
            "Only state facts. Use bullet points. If no data found, say so explicitly."
        ),
    },
    {
        "name": "risks",
        "label": "Risk Factors",
        "queries": [
            "{company} risk warning problems challenges 2025 2026",
            "{company} debt lawsuit regulation customer concentration",
        ],
        "prompt": (
            "Identify the key risk factors for {company}:\n"
            "- Financial risks: high debt, declining margins, cash burn, covenant issues\n"
            "- Operational risks: customer concentration, supply chain, key person dependency\n"
            "- Legal/regulatory: lawsuits, investigations, regulatory changes\n"
            "- Macro exposure: currency risk, interest rate sensitivity, cyclicality\n"
            "- Competitive threats: market disruption, pricing pressure, market share loss\n"
            "- ESG/governance: controversies, related-party transactions, compensation issues\n"
            "Only state facts found in the text. Use bullet points. Rate each risk as HIGH/MEDIUM/LOW if possible."
        ),
    },
]


# ---------------------------------------------------------------------------
# HTML parsing
# ---------------------------------------------------------------------------

class _HTMLTextExtractor(HTMLParser):
    """Strip HTML tags, keep text content."""

    def __init__(self):
        super().__init__()
        self._text: list[str] = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "footer", "header", "noscript"):
            self._skip = True

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer", "header", "noscript"):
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
# Search & fetch
# ---------------------------------------------------------------------------

async def _ddg_search(query: str, max_results: int = 4) -> list[dict]:
    """Search DuckDuckGo and return [{title, url, snippet}]."""
    try:
        async with httpx.AsyncClient(
            headers=HEADERS, timeout=15.0, follow_redirects=True
        ) as c:
            r = await c.post(DDG_URL, data={"q": query, "b": ""})
            if r.status_code != 200:
                logger.warning("DDG returned %d for: %s", r.status_code, query)
                return []

            html = r.text
            results = []

            link_pat = re.compile(
                r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
                re.DOTALL,
            )
            snippet_pat = re.compile(
                r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
                re.DOTALL,
            )

            links = link_pat.findall(html)
            snippets = snippet_pat.findall(html)

            for i, (url, title) in enumerate(links[:max_results]):
                actual_url = url
                m = re.search(r'uddg=([^&]+)', url)
                if m:
                    actual_url = unquote(m.group(1))

                snippet = ""
                if i < len(snippets):
                    snippet = re.sub(r'<[^>]+>', '', snippets[i]).strip()

                title_clean = re.sub(r'<[^>]+>', '', title).strip()
                if actual_url and title_clean:
                    results.append({
                        "title": title_clean,
                        "url": actual_url,
                        "snippet": snippet,
                    })

            return results
    except Exception as e:
        logger.warning("DDG search failed: %s", e)
        return []


async def _fetch_page_text(url: str, max_chars: int = 12000) -> str:
    """Fetch a web page and return stripped text (truncated)."""
    try:
        async with httpx.AsyncClient(
            headers=HEADERS, timeout=10.0, follow_redirects=True
        ) as c:
            r = await c.get(url)
            if r.status_code != 200:
                return ""
            text = _html_to_text(r.text)
            text = re.sub(r'\n{3,}', '\n\n', text)
            return text[:max_chars]
    except Exception:
        return ""


async def _search_and_fetch(queries: list[str], max_pages: int = 4) -> tuple[list[str], list[str]]:
    """Run multiple search queries, deduplicate, fetch pages.

    Returns (page_texts, source_urls).
    """
    all_results: list[dict] = []
    for q in queries:
        results = await _ddg_search(q, max_results=3)
        all_results.extend(results)
        # Small delay between searches to avoid rate limiting
        await asyncio.sleep(0.3)

    # Deduplicate by URL
    seen: set[str] = set()
    unique = []
    for r in all_results:
        if r["url"] not in seen:
            seen.add(r["url"])
            unique.append(r)

    if not unique:
        return [], []

    # Fetch top pages in parallel
    to_fetch = unique[:max_pages]
    page_texts = await asyncio.gather(*[_fetch_page_text(r["url"]) for r in to_fetch])

    valid = [t for t in page_texts if len(t) > 200]
    urls = [r["url"] for r in to_fetch]

    return valid, urls


# ---------------------------------------------------------------------------
# Ollama extraction
# ---------------------------------------------------------------------------

async def _ollama_extract(prompt: str, page_texts: list[str]) -> str:
    """Use Ollama to extract information from web pages given a focused prompt."""
    combined = "\n\n---\n\n".join(page_texts)
    combined = combined[:18000]

    full_prompt = f"""{prompt}

If the text does not contain relevant information, say "No data found."
Only state facts from the text — do not speculate or invent data.
Extract ALL specific numbers, names, dates, and data points. Be comprehensive.

Web page content:

{combined}"""

    try:
        async with httpx.AsyncClient(timeout=90.0) as c:
            r = await c.post(OLLAMA_URL, json={
                "model": settings.ollama_model,
                "prompt": full_prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": 1536,
                    "num_ctx": 32768,
                },
            })
            if r.status_code != 200:
                return ""
            return r.json().get("response", "")
    except Exception as e:
        logger.warning("Ollama extraction failed: %s", e)
        return ""


# ---------------------------------------------------------------------------
# Main research functions
# ---------------------------------------------------------------------------

async def _research_lens(
    company_name: str, lens: dict
) -> dict:
    """Run a single research lens: search, fetch, extract."""
    queries = [q.format(company=company_name) for q in lens["queries"]]
    prompt = lens["prompt"].format(company=company_name)

    page_texts, source_urls = await _search_and_fetch(queries, max_pages=4)

    if not page_texts:
        return {
            "name": lens["name"],
            "label": lens["label"],
            "summary": "No data found — web pages could not be fetched.",
            "sources": source_urls,
        }

    summary = await _ollama_extract(prompt, page_texts)

    return {
        "name": lens["name"],
        "label": lens["label"],
        "summary": summary or "No relevant data extracted.",
        "sources": source_urls,
    }


async def research_company(company_name: str) -> dict:
    """Deep research on a company through all lenses.

    Returns {company, lenses: [{name, label, summary, sources}], error}.
    """
    cache_key = f"research_{company_name}"
    if cache_key in _cache:
        return _cache[cache_key]

    # Run lenses sequentially (each does 2 searches + page fetches + Ollama)
    # Sequential to avoid overwhelming DDG and Ollama
    lenses_results = []
    all_sources: list[str] = []
    for lens in RESEARCH_LENSES:
        try:
            res = await _research_lens(company_name, lens)
            lenses_results.append(res)
            all_sources.extend(res.get("sources", []))
        except Exception as e:
            logger.warning("Lens %s failed for %s: %s", lens["name"], company_name, e)
            lenses_results.append({
                "name": lens["name"],
                "label": lens["label"],
                "summary": f"Research failed: {e}",
                "sources": [],
            })

    # Build combined summary for backward compatibility
    combined_parts = []
    for lr in lenses_results:
        if lr["summary"] and "No data found" not in lr["summary"]:
            combined_parts.append(f"**{lr['label']}**\n{lr['summary']}")
    combined_summary = "\n\n".join(combined_parts)

    # Deduplicate sources
    seen: set[str] = set()
    unique_sources = []
    for s in all_sources:
        if s not in seen:
            seen.add(s)
            unique_sources.append(s)

    result = {
        "company": company_name,
        "summary": combined_summary,
        "lenses": lenses_results,
        "sources": unique_sources,
        "error": None,
    }
    _cache[cache_key] = result
    return result


async def research_companies(company_names: list[str]) -> list[dict]:
    """Research multiple companies (sequential to be kind to DDG/Ollama)."""
    results = []
    for name in company_names:
        results.append(await research_company(name))
    return results
