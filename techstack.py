"""Level 3 light: technology stack detection and focus area extraction."""

from bs4 import BeautifulSoup


# More specific signatures prevent substring false-positives on short names
# (e.g. bare "react" or "vue" would hit words like "proactive" or "venue").
SIGNATURES: dict[str, list[str]] = {
    "WordPress": ["wp-content", "wp-includes", "wp-json"],
    "React": ["react-dom", "react/cjs", "/react@", "react.production.min.js"],
    "Next.js": ["_next/static", "__next_data", "next/dist"],
    "Vue": ["vue.js", "vue.min.js", "vue@", "/vue/", "vue.esm"],
    "Angular": ["ng-version", "angular.js", "angular/core"],
    "Shopify": ["cdn.shopify.com", "myshopify.com"],
    "jQuery": ["jquery.min.js", "jquery.js", "/jquery@", "jquery/dist"],
    "Bootstrap": ["bootstrap.min.css", "bootstrap.css", "bootstrap.min.js"],
    "Tailwind": ["tailwindcss", "tailwind.min.css"],
    "Google Analytics": ["googletagmanager.com", "google-analytics.com", "gtag/js", "ga.js"],
    "Cloudflare": ["cdn.cloudflare.com", "cloudflareinsights.com"],
    "Wix": ["wixstatic.com", ".wix.com"],
    "Webflow": ["webflow.io", "webflow.com"],
    "Gatsby": ["gatsby-chunk", "__gatsby"],
    "Drupal": ["drupal.js", "sites/default/files"],
    "Magento": ["mage/cookies.js", "magento"],
}

# Cloudflare's proprietary response header keys identify its CDN even when
# the HTML contains no Cloudflare assets.
_CLOUDFLARE_HEADER_KEYS = {"cf-ray", "cf-cache-status", "cf-request-id"}


def detect_tech(html_text: str, headers: dict) -> list[str]:
    """Return detected technologies from HTML text and response headers."""
    combined = html_text.lower()
    # Include both keys and values so e.g. "X-Powered-By: PHP" is searchable
    header_text = " ".join(
        f"{k.lower()} {str(v).lower()}" for k, v in headers.items()
    )
    search_space = combined + " " + header_text

    detected: list[str] = []
    for name, signatures in SIGNATURES.items():
        if any(sig in search_space for sig in signatures):
            detected.append(name)

    # Cloudflare-specific: presence of CF-* header keys is definitive
    if "Cloudflare" not in detected:
        lower_keys = {k.lower() for k in headers}
        if _CLOUDFLARE_HEADER_KEYS & lower_keys:
            detected.append("Cloudflare")

    return detected


def get_focus_areas(soup: BeautifulSoup) -> list[str]:
    """Return up to 5 focus areas from h2 headings.

    Meta keywords are omitted — the tag is obsolete and rarely maintained.
    """
    areas: list[str] = []
    for heading in soup.find_all("h2"):
        text = heading.get_text(strip=True)
        if text and len(text) < 80:
            areas.append(text)
        if len(areas) >= 5:
            break
    return areas
