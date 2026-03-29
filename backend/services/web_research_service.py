"""
Web Research Service — searches the web for company financial data
and uses Ollama to extract/summarize quarterly results.

Flow: DuckDuckGo search → fetch top pages → strip HTML → Ollama extraction.
"""
import asyncio
import logging
import re
from html.parser import HTMLParser

import httpx
from cachetools import TTLCache

from config import settings

logger = logging.getLogger(__name__)

_cache: TTLCache = TTLCache(maxsize=64, ttl=settings.cache_ttl_fundamentals)

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "gemma2:9b"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
}
DDG_URL = "https://html.duckduckgo.com/html/"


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
    """Convert HTML to plain text, stripping tags and scripts."""
    extractor = _HTMLTextExtractor()
    try:
        extractor.feed(html)
    except Exception:
        pass
    return extractor.get_text()


async def _ddg_search(query: str, max_results: int = 5) -> list[dict]:
    """Search DuckDuckGo and return a list of {title, url, snippet}."""
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15.0, follow_redirects=True) as c:
            r = await c.post(DDG_URL, data={"q": query, "b": ""})
            if r.status_code != 200:
                logger.warning("DuckDuckGo returned %d for query: %s", r.status_code, query)
                return []

            html = r.text
            results = []

            # Parse DuckDuckGo HTML results
            # Results are in <a class="result__a" href="...">title</a>
            # and <a class="result__snippet" ...>snippet</a>
            link_pattern = re.compile(
                r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
                re.DOTALL,
            )
            snippet_pattern = re.compile(
                r'<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
                re.DOTALL,
            )

            links = link_pattern.findall(html)
            snippets = snippet_pattern.findall(html)

            for i, (url, title) in enumerate(links[:max_results]):
                # DuckDuckGo wraps URLs in a redirect; extract the actual URL
                actual_url = url
                uddg_match = re.search(r'uddg=([^&]+)', url)
                if uddg_match:
                    from urllib.parse import unquote
                    actual_url = unquote(uddg_match.group(1))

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
        logger.warning("DuckDuckGo search failed: %s", e)
        return []


async def _fetch_page_text(url: str, max_chars: int = 8000) -> str:
    """Fetch a web page and return its text content (truncated)."""
    try:
        async with httpx.AsyncClient(
            headers=HEADERS, timeout=10.0, follow_redirects=True
        ) as c:
            r = await c.get(url)
            if r.status_code != 200:
                return ""
            text = _html_to_text(r.text)
            # Collapse whitespace and truncate
            text = re.sub(r'\n{3,}', '\n\n', text)
            return text[:max_chars]
    except Exception:
        return ""


async def _ollama_extract(company_name: str, page_texts: list[str]) -> str:
    """Use Ollama to extract financial data from web pages."""
    combined = "\n\n---\n\n".join(page_texts)
    # Truncate to fit context
    combined = combined[:12000]

    prompt = f"""You are a financial data extraction assistant. Extract key financial information about {company_name} from the following web pages.

Focus on:
- Latest quarterly/annual revenue, earnings, and growth rates
- Key financial metrics (margins, cash flow, debt levels)
- Recent news that affects the investment thesis (new products, management changes, regulatory issues, contracts)
- Analyst consensus or price targets if mentioned
- Any guidance or outlook statements from management

If the text does not contain relevant financial data for {company_name}, say "No relevant financial data found."

Be concise. Use bullet points. Only state facts found in the text — do not speculate.

Web page content:

{combined}

Extract the key financial data for {company_name}:"""

    try:
        async with httpx.AsyncClient(timeout=60.0) as c:
            r = await c.post(OLLAMA_URL, json={
                "model": MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": 1024,
                    "num_ctx": 16384,
                },
            })
            if r.status_code != 200:
                return ""
            return r.json().get("response", "")
    except Exception as e:
        logger.warning("Ollama extraction failed for %s: %s", company_name, e)
        return ""


async def research_company(company_name: str) -> dict:
    """Search the web for a company's financial data and extract it with AI.

    Returns {company, summary, sources, error}.
    """
    cache_key = f"research_{company_name}"
    if cache_key in _cache:
        return _cache[cache_key]

    # Search for quarterly results and financial data
    queries = [
        f"{company_name} quarterly report 2025 2026 revenue earnings",
        f"{company_name} financial results latest",
    ]

    all_results = []
    for q in queries:
        results = await _ddg_search(q, max_results=3)
        all_results.extend(results)

    # Deduplicate by URL
    seen_urls: set[str] = set()
    unique_results = []
    for r in all_results:
        if r["url"] not in seen_urls:
            seen_urls.add(r["url"])
            unique_results.append(r)

    if not unique_results:
        result = {
            "company": company_name,
            "summary": "",
            "sources": [],
            "error": "No search results found.",
        }
        _cache[cache_key] = result
        return result

    # Fetch top pages in parallel (max 4)
    fetch_tasks = [_fetch_page_text(r["url"]) for r in unique_results[:4]]
    page_texts = await asyncio.gather(*fetch_tasks)

    # Filter out empty pages
    valid_pages = [t for t in page_texts if len(t) > 200]

    if not valid_pages:
        result = {
            "company": company_name,
            "summary": "",
            "sources": [r["url"] for r in unique_results[:4]],
            "error": "Could not fetch content from search results.",
        }
        _cache[cache_key] = result
        return result

    # Extract financial data with Ollama
    summary = await _ollama_extract(company_name, valid_pages)

    result = {
        "company": company_name,
        "summary": summary,
        "sources": [r["url"] for r in unique_results[:4]],
        "error": None,
    }
    _cache[cache_key] = result
    return result


async def research_companies(company_names: list[str]) -> list[dict]:
    """Research multiple companies in parallel (max 3 concurrent)."""
    sem = asyncio.Semaphore(3)

    async def _limited(name: str):
        async with sem:
            return await research_company(name)

    return await asyncio.gather(*[_limited(n) for n in company_names])
