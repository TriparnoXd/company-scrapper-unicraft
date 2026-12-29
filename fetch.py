import time
import requests
from bs4 import BeautifulSoup
from log import get_logger

logger = get_logger()
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CompanyScraper/1.0)"}
MIN_TEXT_LEN = 500


def get(url, delay=1.0):
    time.sleep(delay)
    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
    except requests.RequestException as e:
        msg = f"network error: {type(e).__name__}"
        logger.warning("FAIL %s (%s)", url, msg)
        return None, {}, msg

    headers = dict(r.headers)
    if r.status_code >= 400:
        msg = f"HTTP {r.status_code}"
        logger.warning("FAIL %s (%s)", url, msg)
        return None, headers, msg

    if "html" not in r.headers.get("Content-Type", "").lower():
        logger.warning("FAIL %s (not html)", url)
        return None, headers, "not html"

    soup = BeautifulSoup(r.text, "html.parser")
    if len(soup.get_text(strip=True)) < MIN_TEXT_LEN:
        logger.warning("WARN %s (low visible text, might need JS)", url)

    logger.info("OK   %s", url)
    return soup, headers, ""
