import time
import requests
from fetch import HEADERS
from log import get_logger

logger = get_logger()
TIMEOUT = 10


def _get_json(url, params=None):
    for _ in range(2):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            if r.status_code == 429:
                wait = int(r.headers.get("Retry-After", "2"))
                logger.warning("Rate limited, sleeping %ss", wait)
                time.sleep(wait)
                continue
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            logger.warning("Request failed %s: %s", url, e)
            return None
    return None


def wikidata(name):
    data = _get_json(
        "https://www.wikidata.org/w/api.php",
        {"action": "wbsearchentities", "search": name, "language": "en", "format": "json", "type": "item"},
    )
    if not data or not data.get("search"):
        return {}

    qid = data["search"][0]["id"]
    entity = _get_json(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json")
    ent = (entity or {}).get("entities", {}).get(qid)
    if not ent:
        return {}

    claims = ent.get("claims", {})

    def first(prop, key=None):
        for c in claims.get(prop, []):
            val = c.get("mainsnak", {}).get("datavalue", {}).get("value")
            if val is not None:
                return val.get(key) if key and isinstance(val, dict) else val
        return None

    # P571 = inception date, P856 = official website
    founded = first("P571", "time")
    return {
        "name": ent.get("labels", {}).get("en", {}).get("value", ""),
        "website": first("P856") or "",
        "description": ent.get("descriptions", {}).get("en", {}).get("value", ""),
        "founded": str(founded).lstrip("+")[:4] if founded else "",
    }


def wikipedia(name):
    data = _get_json(
        "https://en.wikipedia.org/w/api.php",
        {"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1, "titles": name, "format": "json"},
    )
    pages = (data or {}).get("query", {}).get("pages", {})
    if not pages:
        return {}
    extract = next(iter(pages.values())).get("extract", "")
    return {"description": extract[:500]} if extract else {}
