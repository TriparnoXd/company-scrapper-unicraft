"""Level 1 and Level 2 extraction from BeautifulSoup objects."""

import re
import json
from urllib.parse import urlparse
from bs4 import BeautifulSoup


def _text_without_code(soup: BeautifulSoup) -> str:
    """Return collapsed page text with script/style/pre/code tags removed."""
    working = BeautifulSoup(str(soup), "html.parser")
    for tag in working(["script", "style", "pre", "code"]):
        tag.decompose()
    return " ".join(working.get_text(separator=" ").split())


# ─── Level 1 ───────────────────────────────────────────────────────────────

def get_name(soup: BeautifulSoup, url: str) -> str:
    """Extract company name from og:site_name, title, or domain."""
    og = soup.find("meta", property="og:site_name")
    if og and og.get("content", "").strip():
        return og["content"].strip()
    title_tag = soup.find("title")
    if title_tag and title_tag.text.strip():
        raw = re.split(r"[|\-–]", title_tag.text)[0].strip()
        if raw:
            return raw
    return urlparse(url).netloc


def get_emails(soup: BeautifulSoup) -> list[str]:
    """Extract up to 5 unique email addresses; uses code-stripped text for regex."""
    EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
    BAD_EXT = re.compile(r"\.(png|jpg|jpeg|gif|svg|webp)$", re.I)
    found: list[str] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href: str = anchor["href"]
        if href.startswith("mailto:"):
            address = href[7:].split("?")[0].lower().strip()
            if address and address not in seen and not BAD_EXT.search(address):
                seen.add(address)
                found.append(address)

    clean_text = _text_without_code(soup)
    for match in EMAIL_RE.finditer(clean_text):
        address = match.group().lower().strip()
        if address not in seen and not BAD_EXT.search(address):
            seen.add(address)
            found.append(address)
        if len(found) >= 5:
            break

    return found[:5]


def get_phones(soup: BeautifulSoup) -> list[str]:
    """Extract up to 3 phones from tel: links; strict regex fallback on clean text."""
    # Requires a leading + and country code, then 7-14 more digits/separators.
    # Rejects bare number sequences that could be code output.
    PHONE_RE = re.compile(
        r"\+\d{1,3}[\s\-.]?\(?\d{1,4}\)?[\s\-.]?\d{3,5}[\s\-.]?\d{3,5}"
    )
    found: list[str] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href: str = anchor["href"]
        if href.startswith("tel:"):
            number = " ".join(href[4:].strip().split())
            if number and number not in seen:
                seen.add(number)
                found.append(number)

    if len(found) < 3:
        clean_text = _text_without_code(soup)
        for match in PHONE_RE.finditer(clean_text):
            number = " ".join(match.group().split())
            if number not in seen:
                seen.add(number)
                found.append(number)
            if len(found) >= 3:
                break

    return found[:3]


def extract_basic(soup: BeautifulSoup, url: str) -> dict:
    """Return Level 1 record: name, website, emails, phones."""
    parsed = urlparse(url)
    website = f"{parsed.scheme}://{parsed.netloc}"
    return {
        "name": get_name(soup, url),
        "website": website,
        "emails": get_emails(soup),
        "phones": get_phones(soup),
    }


# ─── Level 2 ───────────────────────────────────────────────────────────────

def _is_twitter_url(href: str) -> bool:
    """Return True only when href's netloc is exactly twitter.com or x.com."""
    netloc = urlparse(href).netloc.lower().removeprefix("www.")
    return netloc in {"twitter.com", "x.com"}


def get_socials(soup: BeautifulSoup) -> dict:
    """Return first LinkedIn company and Twitter/X profile links found."""
    linkedin = ""
    twitter = ""
    for anchor in soup.find_all("a", href=True):
        href: str = anchor["href"]
        if not linkedin and "linkedin.com/company" in href:
            linkedin = href
        if not twitter and _is_twitter_url(href):
            twitter = href
        if linkedin and twitter:
            break
    return {"linkedin": linkedin, "twitter": twitter}


def get_description(soup: BeautifulSoup) -> str:
    """Return page description from meta name, og:description, or first long p."""
    meta_desc = soup.find("meta", attrs={"name": "description"})
    if meta_desc and meta_desc.get("content", "").strip():
        return " ".join(meta_desc["content"].strip().split())[:300]
    og_desc = soup.find("meta", property="og:description")
    if og_desc and og_desc.get("content", "").strip():
        return " ".join(og_desc["content"].strip().split())[:300]
    for para in soup.find_all("p"):
        text = para.get_text(strip=True)
        if len(text) > 40:
            return " ".join(text.split())[:300]
    return ""


def get_address(soup: BeautifulSoup) -> str:
    """Extract address from JSON-LD schema, <address> tag, or return empty string."""
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            if isinstance(data, list):
                data = data[0]
            address_data = data.get("address", {})
            if isinstance(address_data, str):
                return address_data
            if isinstance(address_data, dict):
                parts = [
                    address_data.get("streetAddress", ""),
                    address_data.get("addressLocality", ""),
                    address_data.get("addressRegion", ""),
                    address_data.get("addressCountry", ""),
                ]
                result = ", ".join(p for p in parts if p)
                if result:
                    return result
        except (json.JSONDecodeError, AttributeError):
            continue
    address_tag = soup.find("address")
    if address_tag:
        return " ".join(address_tag.get_text(separator=", ", strip=True).split())
    return ""


def get_founded(text: str) -> str:
    """Return 4-digit founding year from clean page text, or empty string."""
    pattern = re.compile(
        r"(?:founded|since|established|est\.)\D{0,20}((?:19|20)\d{2})",
        re.IGNORECASE,
    )
    match = pattern.search(text)
    return match.group(1) if match else ""


def get_services(soup: BeautifulSoup) -> list[str]:
    """Return up to 5 service/product headings from h2/h3 tags only (not nav)."""
    KEYWORDS = re.compile(
        r"\b(?:products?|services?|solutions?|platforms?|offerings?)\b", re.IGNORECASE
    )
    services: list[str] = []
    seen: set[str] = set()

    for tag in soup.find_all(["h2", "h3"]):
        text = tag.get_text(strip=True)
        if text and text not in seen and KEYWORDS.search(text) and len(text) < 100:
            seen.add(text)
            services.append(text)

    return services[:5]


INDUSTRY_KEYWORDS: dict[str, list[str]] = {
    "software": ["software", "saas", "app", "platform", "developer", "cloud", "api"],
    "healthcare": ["health", "medical", "pharma", "clinical", "biotech", "hospital"],
    "finance": ["finance", "fintech", "banking", "investment", "insurance", "payment"],
    "ecommerce": ["ecommerce", "e-commerce", "retail", "shop", "store", "marketplace"],
    "manufacturing": ["manufacturing", "industrial", "factory", "production", "supply chain"],
    "education": ["education", "edtech", "learning", "school", "university", "course"],
}


def get_industry(text: str) -> str:
    """Return best-matching industry keyword category from clean page text."""
    text_lower = text.lower()
    scores: dict[str, int] = {
        industry: sum(1 for kw in keywords if kw in text_lower)
        for industry, keywords in INDUSTRY_KEYWORDS.items()
    }
    best = max(scores, key=lambda k: scores[k])
    return best if scores[best] > 0 else ""


def extract_medium(soup: BeautifulSoup, url: str) -> dict:
    """Return Level 2 fields merged from all medium-extraction functions."""
    text = _text_without_code(soup)
    socials = get_socials(soup)
    return {
        "linkedin": socials["linkedin"],
        "twitter": socials["twitter"],
        "address": get_address(soup),
        "description": get_description(soup),
        "founded": get_founded(text),
        "services": get_services(soup),
        "industry": get_industry(text),
    }
