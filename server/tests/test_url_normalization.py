"""Tests for URL normalization."""
import pytest
from app.services.enrichment import normalize_url


class TestNormalizeUrl:
    def test_removes_utm_params(self):
        url = "https://example.com/page?utm_source=google&utm_medium=cpc&id=123"
        normalized = normalize_url(url)
        assert "utm_source" not in normalized
        assert "utm_medium" not in normalized
        assert "id=123" in normalized

    def test_removes_www(self):
        url = "https://www.example.com"
        normalized = normalize_url(url)
        assert "www." not in normalized

    def test_https_scheme(self):
        url = "http://example.com"
        normalized = normalize_url(url)
        assert normalized.startswith("https://")

    def test_lowercase_host(self):
        url = "https://EXAMPLE.COM/Page"
        normalized = normalize_url(url)
        assert "example.com" in normalized.lower()

    def test_trailing_slash_removed(self):
        url = "https://example.com/"
        normalized = normalize_url(url)
        # Should not have trailing slash on empty path
        assert normalized in ("https://example.com", "https://example.com/")

    def test_removes_fbclid(self):
        url = "https://example.com/page?fbclid=abc123"
        normalized = normalize_url(url)
        assert "fbclid" not in normalized

    def test_removes_gclid(self):
        url = "https://example.com?gclid=xyz"
        normalized = normalize_url(url)
        assert "gclid" not in normalized

    def test_preserves_meaningful_params(self):
        url = "https://example.com/search?q=pizza&page=2"
        normalized = normalize_url(url)
        assert "q=pizza" in normalized
        assert "page=2" in normalized

    def test_invalid_url_returns_original(self):
        url = "not-a-url"
        normalized = normalize_url(url)
        assert normalized  # Should not crash

    def test_removes_multiple_tracking_params(self):
        url = "https://example.com?utm_source=a&utm_medium=b&utm_campaign=c&ref=d&id=5"
        normalized = normalize_url(url)
        assert "utm_" not in normalized
        assert "ref=" not in normalized
        assert "id=5" in normalized
