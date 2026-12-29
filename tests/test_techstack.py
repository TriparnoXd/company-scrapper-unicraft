from bs4 import BeautifulSoup
import techstack

WORDPRESS_HTML = """
<html><body>
  <link rel="stylesheet" href="/wp-content/themes/main.css">
  <script src="/wp-content/plugins/contact.js"></script>
</body></html>
"""

REACT_HTML = """
<html><body>
  <div id="root"></div>
  <script src="/_next/static/chunks/main.js"></script>
  <script src="/react-dom.production.min.js"></script>
</body></html>
"""

COMBINED_HTML = """
<html><body>
  <link rel="stylesheet" href="/wp-content/style.css">
  <script src="https://cdn.shopify.com/s/files/shop.js"></script>
  <script src="https://www.googletagmanager.com/gtag.js"></script>
</body></html>
"""


def test_detect_wordpress():
    assert "WordPress" in techstack.detect_tech(WORDPRESS_HTML, {})


def test_detect_react_nextjs():
    detected = techstack.detect_tech(REACT_HTML, {})
    assert "React" in detected
    assert "Next.js" in detected


def test_detect_multiple():
    detected = techstack.detect_tech(COMBINED_HTML, {})
    assert "WordPress" in detected
    assert "Shopify" in detected
    assert "Google Analytics" in detected


def test_detect_from_server_header():
    detected = techstack.detect_tech("", {"CF-Ray": "abc123", "CF-Cache-Status": "HIT"})
    assert "Cloudflare" in detected


def test_detect_cloudflare_from_html():
    html = '<script src="https://cdn.cloudflareinsights.com/beacon.min.js"></script>'
    assert "Cloudflare" in techstack.detect_tech(html, {})


def test_detect_empty_html():
    assert techstack.detect_tech("", {}) == []


def test_no_false_positive_on_short_names():
    html = "<html><body><p>Be proactive. Walk down the avenue.</p></body></html>"
    detected = techstack.detect_tech(html, {})
    assert "React" not in detected
    assert "Vue" not in detected


def test_get_focus_areas_from_h2():
    soup = BeautifulSoup("<html><body><h2>Cloud Solutions</h2><h2>AI Services</h2></body></html>", "html.parser")
    areas = techstack.get_focus_areas(soup)
    assert "Cloud Solutions" in areas
    assert "AI Services" in areas
    assert len(areas) <= 5


def test_get_focus_areas_skips_long_headings():
    long_text = "A" * 90
    soup = BeautifulSoup(f"<html><body><h2>{long_text}</h2><h2>Short</h2></body></html>", "html.parser")
    areas = techstack.get_focus_areas(soup)
    assert long_text not in areas
    assert "Short" in areas


def test_get_focus_areas_empty():
    soup = BeautifulSoup("<html><body></body></html>", "html.parser")
    assert techstack.get_focus_areas(soup) == []
