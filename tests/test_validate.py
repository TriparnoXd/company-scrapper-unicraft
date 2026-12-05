"""Tests for validate.py — URL validation, normalisation, deduplication."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unittest.mock import patch, MagicMock
import validate


def test_valid_url():
    assert validate.is_valid_url("https://example.com") is True


def test_valid_url_http():
    assert validate.is_valid_url("http://example.com") is True


def test_invalid_url_no_scheme():
    assert validate.is_valid_url("example.com") is False


def test_invalid_url_garbage():
    assert validate.is_valid_url("not_a_url_at_all") is False


def test_invalid_url_no_dot():
    assert validate.is_valid_url("https://localhost") is False


def test_normalize_adds_https():
    assert validate.normalize("example.com") == "https://example.com"


def test_normalize_strips_trailing_slash():
    assert validate.normalize("https://example.com/") == "https://example.com"


def test_normalize_strips_fragment():
    assert validate.normalize("https://example.com#section") == "https://example.com"


def test_is_reachable_success():
    mock_response = MagicMock()
    mock_response.status_code = 200
    with patch("validate.requests.head", return_value=mock_response):
        assert validate.is_reachable("https://example.com") is True


def test_is_reachable_404():
    mock_response = MagicMock()
    mock_response.status_code = 404
    with patch("validate.requests.head", return_value=mock_response):
        assert validate.is_reachable("https://example.com") is False


def test_is_reachable_network_error():
    import requests as req
    with patch("validate.requests.head", side_effect=req.RequestException("timeout")):
        assert validate.is_reachable("https://unreachable.invalid") is False


def test_is_reachable_405_falls_back_to_get():
    head_response = MagicMock()
    head_response.status_code = 405
    get_response = MagicMock()
    get_response.status_code = 200
    with patch("validate.requests.head", return_value=head_response):
        with patch("validate.requests.get", return_value=get_response):
            assert validate.is_reachable("https://example.com") is True


def test_clean_urls_deduplicates_domains():
    """clean_urls rejects duplicate domains without making network calls."""
    valid, rejected = validate.clean_urls([
        "https://example.com",
        "https://example.com/page",
    ])
    assert len(valid) == 1
    assert len(rejected) == 1


def test_clean_urls_rejects_garbage():
    valid, rejected = validate.clean_urls(["not_a_url"])
    assert valid == []
    assert "not_a_url" in rejected


def test_clean_urls_no_network_call():
    """clean_urls must not trigger any HTTP requests (reachability removed)."""
    import requests as req
    with patch("validate.requests.head", side_effect=AssertionError("network called")):
        with patch("validate.requests.get", side_effect=AssertionError("network called")):
            valid, _ = validate.clean_urls(["https://acme.com", "https://beta.io"])
    assert len(valid) == 2
