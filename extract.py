import json
import re
from urllib.parse import urlparse
from bs4 import BeautifulSoup

EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
BAD_EXT_RE = re.compile(r"\.(png|jpg|jpeg|gif|svg|webp)$", re.I)
PHONE_RE = re.compile(r"\+\d{1,3}[\s\-.]?\(?\d{1,4}\)?[\s\-.]?\d{3,5}[\s\-.]?\d{3,5}")
FOUNDED_RE = re.compile(r"(?:founded|since|established|est\.)\D{0,20}((?:19|20)\d{2})", re.I)
SERVICE_RE = re.compile(r"\b(?:products?|services?|solutions?|platforms?|offerings?)\b", re.I)

INDUSTRY_KEYWORDS = {
    "software": ["software", "saas", "app", "platform", "developer", "cloud", "api"],
    "healthcare": ["health", "medical", "pharma", "clinical", "biotech", "hospital"],
    "finance": ["finance", "fintech", "banking", "investment", "insurance", "payment"],
    "ecommerce": ["ecommerce", "e-commerce", "retail", "shop", "store", "marketplace"],
    "manufacturing": ["manufacturing", "industrial", "factory", "production", "supply chain"],
    "education": ["education", "edtech", "learning", "school", "university", "course"],
}


def visible_text(soup):
    # strip code/script blocks so example emails and number arrays don't leak into regex matches
    copy = BeautifulSoup(str(soup), "html.parser")
    for tag in copy(["script", "style", "pre", "code"]):
        tag.decompose()
    return " ".join(copy.get_text(" ").split())


def get_name(soup, url):
    og = soup.find("meta", property="og:site_name")
    if og and og.get("content", "").strip():
        return og["content"].strip()

    title = soup.find("title")
    if title and title.text.strip():
        name = re.split(r"[|\-–]", title.text)[0].strip()
        if name:
            return name

    return urlparse(url).netloc


def get_emails(soup):
    emails = []

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("mailto:"):
            addr = href[7:].split("?")[0].lower().strip()
            if addr and addr not in emails and not BAD_EXT_RE.search(addr):
                emails.append(addr)

    for m in EMAIL_RE.finditer(visible_text(soup)):
        addr = m.group().lower().strip()
        if addr not in emails and not BAD_EXT_RE.search(addr):
            emails.append(addr)
        if len(emails) >= 5:
            break

    return emails[:5]


def get_phones(soup):
    phones = []

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith("tel:"):
            num = " ".join(href[4:].split())
            if num and num not in phones:
                phones.append(num)

    if len(phones) < 3:
        for m in PHONE_RE.finditer(visible_text(soup)):
            num = " ".join(m.group().split())
            if num not in phones:
                phones.append(num)
            if len(phones) >= 3:
                break

    return phones[:3]


def extract_basic(soup, url):
    p = urlparse(url)
    return {
        "name": get_name(soup, url),
        "website": f"{p.scheme}://{p.netloc}",
        "emails": get_emails(soup),
        "phones": get_phones(soup),
    }


def get_socials(soup):
    linkedin = ""
    twitter = ""

    for a in soup.find_all("a", href=True):
        href = a["href"]
        if not linkedin and "linkedin.com/company" in href:
            linkedin = href
        if not twitter:
            host = urlparse(href).netloc.lower().removeprefix("www.")
            if host in ("twitter.com", "x.com"):
                twitter = href
        if linkedin and twitter:
            break

    return {"linkedin": linkedin, "twitter": twitter}


def get_description(soup):
    meta = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", property="og:description")
    if meta and meta.get("content", "").strip():
        return " ".join(meta["content"].split())[:300]

    for p in soup.find_all("p"):
        text = p.get_text(strip=True)
        if len(text) > 40:
            return " ".join(text.split())[:300]

    return ""


def get_address(soup):
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
            if isinstance(data, list):
                data = data[0] if data else {}
            addr = data.get("address", {})
            if isinstance(addr, str) and addr.strip():
                return addr.strip()
            if isinstance(addr, dict):
                parts = [
                    addr.get("streetAddress", ""),
                    addr.get("addressLocality", ""),
                    addr.get("addressRegion", ""),
                    addr.get("addressCountry", ""),
                ]
                joined = ", ".join(part for part in parts if part)
                if joined:
                    return joined
        except (json.JSONDecodeError, AttributeError, IndexError, TypeError):
            continue

    tag = soup.find("address")
    return " ".join(tag.get_text(", ", strip=True).split()) if tag else ""


def get_founded(text):
    m = FOUNDED_RE.search(text)
    return m.group(1) if m else ""


def get_services(soup):
    services = []
    for tag in soup.find_all(["h2", "h3"]):
        text = tag.get_text(strip=True)
        if text and text not in services and SERVICE_RE.search(text) and len(text) < 100:
            services.append(text)
    return services[:5]


def get_industry(text):
    low = text.lower()
    scores = {k: sum(1 for kw in words if kw in low) for k, words in INDUSTRY_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else ""


def extract_medium(soup, url=""):
    text = visible_text(soup)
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
