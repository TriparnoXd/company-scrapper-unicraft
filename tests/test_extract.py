"""Tests for extract.py — Level 1 and Level 2 extraction functions."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bs4 import BeautifulSoup
import extract

BASIC_HTML = """
<html>
<head>
  <title>Acme Corp | Cloud Solutions</title>
  <meta name="description" content="We build enterprise cloud solutions.">
  <meta property="og:site_name" content="Acme Corp">
</head>
<body>
  <a href="mailto:hello@acme.com">Contact</a>
  <a href="tel:+1-800-555-1234">Call us</a>
  <a href="https://linkedin.com/company/acme-corp">LinkedIn</a>
  <a href="https://twitter.com/acmecorp">Twitter</a>
  <p>We were founded in 2010 and specialize in cloud services.</p>
  <address>123 Main St, New York, NY</address>
</body>
</html>
"""

EMPTY_HTML = "<html><body><p>Hi</p></body></html>"


def make_soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


# ── name ──────────────────────────────────────────────────────────────────

def test_get_name_og_site_name():
    soup = make_soup(BASIC_HTML)
    assert extract.get_name(soup, "https://acme.com") == "Acme Corp"


def test_get_name_from_title():
    html = "<html><head><title>Beta Inc | Solutions</title></head></html>"
    soup = make_soup(html)
    assert extract.get_name(soup, "https://beta.com") == "Beta Inc"


def test_get_name_fallback_to_domain():
    soup = make_soup(EMPTY_HTML)
    assert extract.get_name(soup, "https://fallback.io") == "fallback.io"


# ── emails ────────────────────────────────────────────────────────────────

def test_get_emails_from_mailto():
    soup = make_soup(BASIC_HTML)
    emails = extract.get_emails(soup)
    assert "hello@acme.com" in emails


def test_get_emails_empty_on_no_emails():
    soup = make_soup(EMPTY_HTML)
    assert extract.get_emails(soup) == []


def test_get_emails_max_5():
    html = "".join(f'<a href="mailto:user{i}@acme.com">e</a>' for i in range(10))
    soup = make_soup(html)
    assert len(extract.get_emails(soup)) <= 5


def test_get_emails_ignores_code_blocks():
    """Emails inside <pre>/<code> must not be extracted."""
    html = """
    <html><body>
      <pre>email = "code_example@fake.com"</pre>
      <code>user@snippet.io</code>
      <a href="mailto:real@company.com">Real contact</a>
    </body></html>
    """
    soup = make_soup(html)
    emails = extract.get_emails(soup)
    assert "real@company.com" in emails
    assert "code_example@fake.com" not in emails
    assert "user@snippet.io" not in emails


# ── phones ────────────────────────────────────────────────────────────────

def test_get_phones_from_tel():
    soup = make_soup(BASIC_HTML)
    phones = extract.get_phones(soup)
    assert "+1-800-555-1234" in phones


def test_get_phones_empty_on_no_phones():
    soup = make_soup(EMPTY_HTML)
    assert extract.get_phones(soup) == []


def test_get_phones_ignores_code_sequences():
    """Bare digit sequences from code blocks must not be extracted as phones."""
    html = """
    <html><body>
      <pre>0 1 1 2 3 5 8 13 21 34 55 89 144 233 377</pre>
      <code>result = 5.666666666666667</code>
      <a href="tel:+442012345678">Call London</a>
    </body></html>
    """
    soup = make_soup(html)
    phones = extract.get_phones(soup)
    assert "+442012345678" in phones
    assert len(phones) == 1


# ── socials ───────────────────────────────────────────────────────────────

def test_get_socials_linkedin_and_twitter():
    soup = make_soup(BASIC_HTML)
    socials = extract.get_socials(soup)
    assert "linkedin.com/company/acme-corp" in socials["linkedin"]
    assert "twitter.com/acmecorp" in socials["twitter"]


def test_get_socials_missing():
    soup = make_soup(EMPTY_HTML)
    socials = extract.get_socials(soup)
    assert socials["linkedin"] == ""
    assert socials["twitter"] == ""


def test_get_socials_no_false_positive_on_x_subdomain():
    """dropbox.com contains 'x.com' as a substring but must not match."""
    html = '<html><body><a href="https://www.dropbox.com/share">Dropbox</a></body></html>'
    soup = make_soup(html)
    socials = extract.get_socials(soup)
    assert socials["twitter"] == ""


def test_get_socials_x_com_matches():
    """x.com profile links must be matched as Twitter."""
    html = '<html><body><a href="https://x.com/acmecorp">X</a></body></html>'
    soup = make_soup(html)
    socials = extract.get_socials(soup)
    assert "x.com/acmecorp" in socials["twitter"]


# ── founded ───────────────────────────────────────────────────────────────

def test_get_founded_found():
    text = "Company founded in 2010 for cloud needs."
    assert extract.get_founded(text) == "2010"


def test_get_founded_not_found():
    assert extract.get_founded("No founding info here.") == ""


# ── description ───────────────────────────────────────────────────────────

def test_get_description_meta():
    soup = make_soup(BASIC_HTML)
    desc = extract.get_description(soup)
    assert "enterprise cloud solutions" in desc


def test_get_description_fallback_paragraph():
    html = "<html><body><p>Short</p><p>This is a longer description of the company that exceeds 40 chars.</p></body></html>"
    soup = make_soup(html)
    desc = extract.get_description(soup)
    assert "longer description" in desc


def test_get_description_empty():
    soup = make_soup(EMPTY_HTML)
    assert extract.get_description(soup) == ""


# ── services ──────────────────────────────────────────────────────────────

def test_get_services_ignores_nav_labels():
    """Nav labels like 'Other Platforms' must not appear in services."""
    html = """
    <html><body>
      <nav><a href="/platforms">Other Platforms</a></nav>
      <h2>Our Cloud Services</h2>
    </body></html>
    """
    soup = make_soup(html)
    services = extract.get_services(soup)
    assert "Other Platforms" not in services
    assert "Our Cloud Services" in services


# ── missing data case ─────────────────────────────────────────────────────

def test_extract_basic_no_crash_on_empty():
    soup = make_soup(EMPTY_HTML)
    record = extract.extract_basic(soup, "https://empty.com")
    assert record["name"] != ""
    assert record["emails"] == []
    assert record["phones"] == []


def test_extract_medium_no_crash_on_empty():
    soup = make_soup(EMPTY_HTML)
    record = extract.extract_medium(soup, "https://empty.com")
    assert record["linkedin"] == ""
    assert record["founded"] == ""
