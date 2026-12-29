from urllib.parse import urlparse, urlunparse
import requests
from fetch import HEADERS
from log import get_logger

logger = get_logger()


def is_valid_url(url):
    try:
        p = urlparse(url)
        return p.scheme in ("http", "https") and "." in p.netloc
    except Exception:
        return False


def normalize(url):
    url = url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    p = urlparse(url)
    return urlunparse(p._replace(fragment="", path=p.path.rstrip("/")))


def is_reachable(url):
    try:
        r = requests.head(url, timeout=10, allow_redirects=True, headers=HEADERS)
        if r.status_code == 405:
            r = requests.get(url, timeout=10, allow_redirects=True, headers=HEADERS)
        return r.status_code < 400
    except requests.RequestException:
        return False


def clean_urls(urls):
    valid, rejected = [], []
    seen = set()

    for raw in urls:
        url = normalize(raw)
        if not is_valid_url(url):
            logger.warning("Rejected %s (invalid URL)", raw)
            rejected.append(raw)
            continue

        domain = urlparse(url).netloc
        if domain in seen:
            logger.info("Rejected %s (duplicate %s)", raw, domain)
            rejected.append(raw)
            continue

        seen.add(domain)
        valid.append(url)

    return valid, rejected
