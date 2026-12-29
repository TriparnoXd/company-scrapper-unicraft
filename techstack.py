SIGNATURES = {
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

CF_HEADERS = {"cf-ray", "cf-cache-status", "cf-request-id"}


def detect_tech(html_text, headers):
    header_text = " ".join(f"{k.lower()} {str(v).lower()}" for k, v in headers.items())
    blob = f"{html_text.lower()} {header_text}"
    found = [name for name, sigs in SIGNATURES.items() if any(s in blob for s in sigs)]
    if "Cloudflare" not in found and CF_HEADERS & {k.lower() for k in headers}:
        found.append("Cloudflare")
    return found


def get_focus_areas(soup):
    areas = []
    for h2 in soup.find_all("h2"):
        text = h2.get_text(strip=True)
        if text and len(text) < 80:
            areas.append(text)
        if len(areas) >= 5:
            break
    return areas
