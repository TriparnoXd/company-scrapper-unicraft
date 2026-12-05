"""Integration tests for process_url in main.py."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unittest.mock import patch
from bs4 import BeautifulSoup
import main

SAMPLE_HTML = """
<html>
<head>
  <title>TestCo | Software Solutions</title>
  <meta name="description" content="A leading software company.">
  <meta property="og:site_name" content="TestCo">
</head>
<body>
  <a href="mailto:info@testco.com">Email</a>
  <a href="tel:+1234567890">Phone</a>
  <a href="https://linkedin.com/company/testco">LinkedIn</a>
  <p>TestCo was founded in 2015 and delivers SaaS solutions.</p>
</body>
</html>
"""

SPARSE_HTML = """
<html>
<head><title>Blank Corp</title></head>
<body><p>Welcome.</p></body>
</html>
"""


def test_process_url_success():
    """process_url returns a full record with status ok when page has contact/info."""
    mock_soup = BeautifulSoup(SAMPLE_HTML, "html.parser")
    mock_headers = {"Content-Type": "text/html"}

    with patch("main.fetch.get", return_value=(mock_soup, mock_headers, "")):
        record = main.process_url("https://testco.com", delay=0)

    assert record["status"] == "ok"
    assert record["name"] == "TestCo"
    assert "info@testco.com" in record["emails"]
    assert record["website"] == "https://testco.com"
    # All schema keys present
    for key in ["name", "website", "emails", "phones", "linkedin", "twitter",
                "address", "description", "founded", "services", "industry",
                "tech_stack", "focus_areas", "status"]:
        assert key in record


def test_process_url_fetch_failure():
    """process_url returns an error record when fetch fails."""
    with patch("main.fetch.get", return_value=(None, {}, "HTTP 503")):
        record = main.process_url("https://broken.com", delay=0)

    assert record["status"].startswith("error")
    assert record["website"] == "https://broken.com"


def test_process_url_partial_status_on_sparse_page():
    """process_url marks status partial when no contact info or description found."""
    mock_soup = BeautifulSoup(SPARSE_HTML, "html.parser")
    mock_headers = {"Content-Type": "text/html"}

    with patch("main.fetch.get", return_value=(mock_soup, mock_headers, "")):
        record = main.process_url("https://blank.com", delay=0)

    assert record["status"] == "partial"
    assert record["name"] == "Blank Corp"
