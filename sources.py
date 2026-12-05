"""Alternative company sources: Wikidata and Wikipedia (no API key needed)."""

import time

import requests
from log import get_logger

logger = get_logger()
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; CompanyScraper/1.0)"}
TIMEOUT = 10


def _get_json(url, params=None):
    for attempt in range(2):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
            if r.status_code == 429:
                retry = int(r.headers.get("Retry-After", "2"))
                logger.warning("Rate limited, sleeping %ss", retry)
                time.sleep(retry)
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as error:
            logger.warning("Request failed %s: %s", url, error)
            return None
    return None


def wikidata(name):
    """Return {name, website, description, founded} from Wikidata, else {}."""
    data = _get_json(
        "https://www.wikidata.org/w/api.php",
        {"action": "wbsearchentities", "search": name, "language": "en",
         "format": "json", "type": "item"},
    )
    if not data or not data.get("search"):
        return {}
    qid = data["search"][0]["id"]
    entity = _get_json(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json")
    if not entity:
        return {}
    ent = entity["entities"][qid]
    claims = ent.get("claims", {})

    def first(prop, key="id"):
        for c in claims.get(prop, []):
            dv = c["mainsnak"].get("datavalue", {}).get("value")
            if dv is not None:
                return dv if key == "id" or not isinstance(dv, dict) else dv.get(key)
        return None

    founded = first("P571", key="time")
    return {
        "name": ent.get("labels", {}).get("en", {}).get("value", ""),
        "website": first("P856"),
        "description": ent.get("descriptions", {}).get("en", {}).get("value", ""),
        "founded": str(founded).lstrip("+")[:4] if founded else "",
    }


def wikipedia(name):
    """Return {description} from Wikipedia intro, else {}."""
    data = _get_json(
        "https://en.wikipedia.org/w/api.php",
        {"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
         "titles": name, "format": "json"},
    )
    if not data:
        return {}
    page = next(iter(data["query"]["pages"].values()))
    return {"description": page.get("extract", "")[:500]}
