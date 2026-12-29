from urllib.parse import parse_qs, urlparse
import requests
from bs4 import BeautifulSoup
from fetch import HEADERS
from log import get_logger

logger = get_logger()
DDG_URL = "https://html.duckduckgo.com/html/"
SKIP_DOMAINS = {
    "linkedin.com", "crunchbase.com", "wikipedia.org", "facebook.com",
    "twitter.com", "x.com", "youtube.com", "reddit.com",
    "glassdoor.com", "medium.com", "clutch.co",
}


def _is_aggregator(url):
    host = urlparse(url).netloc.lower().removeprefix("www.")
    return any(host == d or host.endswith("." + d) for d in SKIP_DOMAINS)


def search_companies(query, limit=10):
    try:
        r = requests.get(DDG_URL, params={"q": query}, headers=HEADERS, timeout=10)
        r.raise_for_status()
    except requests.RequestException as e:
        logger.error("Search failed for %r: %s", query, e)
        return []

    soup = BeautifulSoup(r.text, "html.parser")
    results = []

    for a in soup.select("a.result__a"):
        href = a.get("href", "")
        # DDG wraps outbound links in a redirect with the real URL in ?uddg=...
        real = parse_qs(urlparse(href).query).get("uddg", [href])[0]
        p = urlparse(real)
        if not p.scheme or not p.netloc:
            continue

        home = f"{p.scheme}://{p.netloc}"
        if home in results or _is_aggregator(home):
            continue

        results.append(home)
        if len(results) >= limit:
            break

    logger.info("Search found %d URLs for %r", len(results), query)
    return results
