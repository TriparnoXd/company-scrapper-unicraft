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


def make_soup(html):
    return BeautifulSoup(html, "html.parser")


def test_get_name_og_site_name():
    assert extract.get_name(make_soup(BASIC_HTML), "https://acme.com") == "Acme Corp"


def test_get_name_from_title():
    soup = make_soup("<html><head><title>Beta Inc | Solutions</title></head></html>")
    assert extract.get_name(soup, "https://beta.com") == "Beta Inc"


def test_get_name_fallback_to_domain():
    assert extract.get_name(make_soup(EMPTY_HTML), "https://fallback.io") == "fallback.io"


def test_get_emails_from_mailto():
    assert "hello@acme.com" in extract.get_emails(make_soup(BASIC_HTML))


def test_get_emails_empty_on_no_emails():
    assert extract.get_emails(make_soup(EMPTY_HTML)) == []


def test_get_emails_max_5():
    html = "".join(f'<a href="mailto:user{i}@acme.com">e</a>' for i in range(10))
    assert len(extract.get_emails(make_soup(html))) <= 5


def test_get_emails_ignores_code_blocks():
    html = """
    <html><body>
      <pre>email = "code_example@fake.com"</pre>
      <code>user@snippet.io</code>
      <a href="mailto:real@company.com">Real contact</a>
    </body></html>
    """
    emails = extract.get_emails(make_soup(html))
    assert "real@company.com" in emails
    assert "code_example@fake.com" not in emails
    assert "user@snippet.io" not in emails


def test_get_phones_from_tel():
    assert "+1-800-555-1234" in extract.get_phones(make_soup(BASIC_HTML))


def test_get_phones_empty_on_no_phones():
    assert extract.get_phones(make_soup(EMPTY_HTML)) == []


def test_get_phones_ignores_code_sequences():
    html = """
    <html><body>
      <pre>0 1 1 2 3 5 8 13 21 34 55 89 144 233 377</pre>
      <code>result = 5.666666666666667</code>
      <a href="tel:+442012345678">Call London</a>
    </body></html>
    """
    phones = extract.get_phones(make_soup(html))
    assert phones == ["+442012345678"]


def test_get_socials_linkedin_and_twitter():
    socials = extract.get_socials(make_soup(BASIC_HTML))
    assert "linkedin.com/company/acme-corp" in socials["linkedin"]
    assert "twitter.com/acmecorp" in socials["twitter"]


def test_get_socials_missing():
    socials = extract.get_socials(make_soup(EMPTY_HTML))
    assert socials["linkedin"] == ""
    assert socials["twitter"] == ""


def test_get_socials_no_false_positive_on_x_subdomain():
    soup = make_soup('<html><body><a href="https://www.dropbox.com/share">Dropbox</a></body></html>')
    assert extract.get_socials(soup)["twitter"] == ""


def test_get_socials_x_com_matches():
    soup = make_soup('<html><body><a href="https://x.com/acmecorp">X</a></body></html>')
    assert "x.com/acmecorp" in extract.get_socials(soup)["twitter"]


def test_get_founded_found():
    assert extract.get_founded("Company founded in 2010 for cloud needs.") == "2010"


def test_get_founded_not_found():
    assert extract.get_founded("No founding info here.") == ""


def test_get_description_meta():
    assert "enterprise cloud solutions" in extract.get_description(make_soup(BASIC_HTML))


def test_get_description_fallback_paragraph():
    html = "<html><body><p>Short</p><p>This is a longer description of the company that exceeds 40 chars.</p></body></html>"
    assert "longer description" in extract.get_description(make_soup(html))


def test_get_description_empty():
    assert extract.get_description(make_soup(EMPTY_HTML)) == ""


def test_get_services_ignores_nav_labels():
    html = """
    <html><body>
      <nav><a href="/platforms">Other Platforms</a></nav>
      <h2>Our Cloud Services</h2>
    </body></html>
    """
    services = extract.get_services(make_soup(html))
    assert "Other Platforms" not in services
    assert "Our Cloud Services" in services


def test_extract_basic_no_crash_on_empty():
    record = extract.extract_basic(make_soup(EMPTY_HTML), "https://empty.com")
    assert record["name"] != ""
    assert record["emails"] == []
    assert record["phones"] == []


def test_extract_medium_no_crash_on_empty():
    record = extract.extract_medium(make_soup(EMPTY_HTML), "https://empty.com")
    assert record["linkedin"] == ""
    assert record["founded"] == ""
