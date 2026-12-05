"""URL format validation, normalisation, and deduplication."""

from urllib.parse import urlparse, urlunparse
import requests
from log import get_logger

logger = get_logger()

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CompanyScraper/1.0)"}


def is_valid_url(url: str) -> bool:
    """Return True if url has an http/https scheme and a dotted netloc."""
    try:
        parsed = urlparse(url)
        return parsed.scheme in {"http", "https"} and "." in parsed.netloc
    except Exception:
        return False


def normalize(url: str) -> str:
    """Add https:// if scheme missing; strip trailing slash and fragments."""
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    clean = parsed._replace(fragment="", path=parsed.path.rstrip("/"))
    return urlunparse(clean)


def is_reachable(url: str) -> bool:
    """Return True if the URL responds with status < 400.

    Not called during normal pipeline — reachability is confirmed by fetch.get.
    Kept as a utility for external use and tests.
    """
    try:
        response = requests.head(url, timeout=10, allow_redirects=True, headers=HEADERS)
        if response.status_code == 405:
            response = requests.get(url, timeout=10, allow_redirects=True, headers=HEADERS)
        return response.status_code < 400
    except requests.RequestException:
        return False


def clean_urls(urls: list[str]) -> tuple[list[str], list[str]]:
    """Normalize, validate format, and dedupe by domain.

    Reachability is not checked here — fetch.get handles unreachable URLs
    gracefully, avoiding a duplicate HTTP round-trip per company.
    Returns (valid_urls, rejected_urls).
    """
    valid: list[str] = []
    rejected: list[str] = []
    seen_domains: set[str] = set()

    for raw in urls:
        normalized = normalize(raw)
        if not is_valid_url(normalized):
            logger.warning("Rejected %s — invalid URL format", raw)
            rejected.append(raw)
            continue
        domain = urlparse(normalized).netloc
        if domain in seen_domains:
            logger.info("Rejected %s — duplicate domain %s", raw, domain)
            rejected.append(raw)
            continue
        seen_domains.add(domain)
        valid.append(normalized)

    return valid, rejected
