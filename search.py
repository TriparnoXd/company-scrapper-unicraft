"""Query DuckDuckGo HTML search and return homepage URLs."""

from urllib.parse import urlparse, parse_qs
import requests
from bs4 import BeautifulSoup
from log import get_logger

logger = get_logger()

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CompanyScraper/1.0)"}
DDG_URL = "https://html.duckduckgo.com/html/"

SKIP_DOMAINS = {
    "linkedin.com", "crunchbase.com", "wikipedia.org", "facebook.com",
    "twitter.com", "x.com", "youtube.com", "reddit.com",
    "glassdoor.com", "medium.com", "clutch.co",
}


def _is_aggregator(url: str) -> bool:
    """Return True if the URL belongs to a known aggregator domain."""
    netloc = urlparse(url).netloc.lower().removeprefix("www.")
    return any(netloc == d or netloc.endswith("." + d) for d in SKIP_DOMAINS)


def _extract_real_url(anchor_href: str) -> str:
    """Extract the real URL from a DuckDuckGo redirect href."""
    parsed = urlparse(anchor_href)
    params = parse_qs(parsed.query)
    real = params.get("uddg", [anchor_href])[0]
    return real


def _homepage(url: str) -> str:
    """Return scheme + netloc only (homepage URL)."""
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def search_companies(query: str, limit: int = 10) -> list[str]:
    """Return up to `limit` unique homepage URLs for the given search query."""
    try:
        response = requests.get(
            DDG_URL, params={"q": query}, headers=HEADERS, timeout=10
        )
        response.raise_for_status()
    except requests.RequestException as error:
        logger.error("Search failed for query %r: %s", query, error)
        return []

    soup = BeautifulSoup(response.text, "html.parser")
    results: list[str] = []
    seen: set[str] = set()

    for anchor in soup.select("a.result__a"):
        href = anchor.get("href", "")
        real_url = _extract_real_url(href)
        homepage = _homepage(real_url)
        if not homepage or homepage in seen:
            continue
        if _is_aggregator(homepage):
            logger.debug("Skipping aggregator: %s", homepage)
            continue
        seen.add(homepage)
        results.append(homepage)
        if len(results) >= limit:
            break

    logger.info("Search found %d URLs for query: %r", len(results), query)
    return results
