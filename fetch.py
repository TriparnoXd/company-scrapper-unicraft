"""Polite HTTP GET with delay, timeout, content-type check, and error logging."""

import time
import requests
from bs4 import BeautifulSoup
from log import get_logger

logger = get_logger()

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CompanyScraper/1.0)"}

# Pages with fewer than this many visible characters are likely JS-rendered shells.
_JS_RENDER_THRESHOLD = 500


def get(url: str, delay: float = 1.0) -> tuple[BeautifulSoup | None, dict, str]:
    """Fetch a URL politely and return (soup, response_headers, error).

    Sleeps `delay` seconds before each request.
    Returns (None, {}, error_message) on any failure.
    """
    time.sleep(delay)
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
    except requests.RequestException as error:
        error_type = type(error).__name__
        message = f"network error: {error_type}"
        logger.warning("FAIL %s — %s", url, message)
        return None, {}, message

    if response.status_code >= 400:
        message = f"HTTP {response.status_code}"
        logger.warning("FAIL %s — %s", url, message)
        return None, dict(response.headers), message

    content_type = response.headers.get("Content-Type", "")
    if "html" not in content_type.lower():
        message = "not html"
        logger.warning("FAIL %s — %s", url, message)
        return None, dict(response.headers), message

    soup = BeautifulSoup(response.text, "html.parser")

    visible_text_length = len(soup.get_text(strip=True))
    if visible_text_length < _JS_RENDER_THRESHOLD:
        logger.warning(
            "WARN %s — only %d visible chars; page may require JS rendering",
            url,
            visible_text_length,
        )

    logger.info("OK   %s", url)
    return soup, dict(response.headers), ""
