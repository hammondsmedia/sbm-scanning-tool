"""Tests for phone number normalization."""
import pytest
from app.services.ocr import normalize_phone, extract_phones


class TestNormalizePhone:
    def test_e164_already_normalized(self):
        assert normalize_phone("+12125551234") == "+12125551234"

    def test_ten_digit_us(self):
        assert normalize_phone("2125551234") == "+12125551234"

    def test_us_with_dashes(self):
        assert normalize_phone("212-555-1234") == "+12125551234"

    def test_us_with_dots(self):
        assert normalize_phone("212.555.1234") == "+12125551234"

    def test_us_with_parens(self):
        assert normalize_phone("(212) 555-1234") == "+12125551234"

    def test_us_with_country_code(self):
        assert normalize_phone("1-212-555-1234") == "+12125551234"

    def test_us_with_plus_one(self):
        assert normalize_phone("+1 212 555 1234") == "+12125551234"

    def test_invalid_phone_returns_none(self):
        assert normalize_phone("12345") is None
        assert normalize_phone("not a phone") is None
        assert normalize_phone("") is None

    def test_800_number(self):
        result = normalize_phone("1-800-555-1234")
        assert result == "+18005551234"


class TestExtractPhones:
    def test_extract_simple_phone(self):
        text = "Call us at 212-555-1234 for more info"
        phones = extract_phones(text)
        assert "+12125551234" in phones

    def test_extract_multiple_phones(self):
        text = "Office: (212) 555-1234 | Mobile: 646-555-5678"
        phones = extract_phones(text)
        assert len(phones) >= 2

    def test_extract_no_phones(self):
        text = "No phone numbers here, just some text."
        phones = extract_phones(text)
        assert phones == []

    def test_deduplication(self):
        text = "Call (212) 555-1234 or dial 212-555-1234"
        phones = extract_phones(text)
        assert len(phones) == 1

    def test_extract_from_sign_text(self):
        text = """
        Joe's Pizza
        123 Main St
        (555) 867-5309
        www.joespizza.com
        """
        phones = extract_phones(text)
        assert "+15558675309" in phones
