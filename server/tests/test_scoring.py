"""Tests for candidate scoring algorithm."""
import pytest
from app.services.enrichment import (
    score_candidate,
    phone_exact_match,
    name_fuzzy_match,
    token_sort_ratio,
    address_token_overlap,
    social_handle_match,
    EvidenceResult,
)
from app.services.ocr import OCRResult


def make_extracted(**kwargs) -> OCRResult:
    defaults = {
        "raw_text": "",
        "business_name": None,
        "phones": [],
        "urls": [],
        "emails": [],
        "address": None,
        "socials": {},
    }
    defaults.update(kwargs)
    return OCRResult(**defaults)


def make_evidence(**kwargs) -> EvidenceResult:
    defaults = {
        "url": "https://example.com",
        "source_type": "search",
        "phones": [],
        "emails": [],
        "address": None,
        "name": None,
        "socials": {},
        "bullets": [],
    }
    defaults.update(kwargs)
    return EvidenceResult(**defaults)


class TestPhoneExactMatch:
    def test_exact_match(self):
        assert phone_exact_match(["+12125551234"], ["+12125551234"]) is True

    def test_no_match(self):
        assert phone_exact_match(["+12125551234"], ["+16465555678"]) is False

    def test_empty_phones(self):
        assert phone_exact_match([], ["+12125551234"]) is False
        assert phone_exact_match(["+12125551234"], []) is False
        assert phone_exact_match([], []) is False

    def test_multiple_phones_one_match(self):
        assert phone_exact_match(["+12125551234", "+16465555678"], ["+16465555678"]) is True


class TestTokenSortRatio:
    def test_identical(self):
        assert token_sort_ratio("Joe's Pizza", "Joe's Pizza") == 1.0

    def test_similar(self):
        ratio = token_sort_ratio("Joe's Pizza Shop", "Joes Pizza")
        assert ratio > 0.6

    def test_different(self):
        ratio = token_sort_ratio("Pizza Palace", "Auto Repair Shop")
        assert ratio < 0.5

    def test_empty_strings(self):
        assert token_sort_ratio("", "something") == 0.0
        assert token_sort_ratio("something", "") == 0.0

    def test_case_insensitive(self):
        r1 = token_sort_ratio("Joe's Pizza", "joes pizza")
        assert r1 > 0.8


class TestScoring:
    def test_zero_match(self):
        extracted = make_extracted(phones=["+12125551234"], business_name="Joe's Pizza")
        evidence = make_evidence(phones=["+19999999999"], name="Completely Different Business")
        score, confidence = score_candidate(extracted, evidence)
        assert score == 0  # phone conflict: -50, no other matches
        assert confidence == "low"

    def test_phone_only_match(self):
        extracted = make_extracted(phones=["+12125551234"])
        evidence = make_evidence(phones=["+12125551234"])
        score, confidence = score_candidate(extracted, evidence)
        assert score == 60
        assert confidence == "medium"

    def test_full_match(self):
        extracted = make_extracted(
            phones=["+12125551234"],
            business_name="Joe's Pizza",
            address="123 Main St, New York, NY",
            socials={"instagram": "@joespizza"},
        )
        evidence = make_evidence(
            phones=["+12125551234"],
            name="Joe's Pizza Shop",
            address="123 Main Street New York",
            socials={"instagram": "@joespizza"},
        )
        score, confidence = score_candidate(extracted, evidence)
        assert score >= 80
        assert confidence == "high"

    def test_conflict_penalty(self):
        extracted = make_extracted(phones=["+12125551234"])
        evidence = make_evidence(phones=["+19995551234"])
        score, confidence = score_candidate(extracted, evidence)
        # Phone conflict: -50, clamped to 0
        assert score == 0
        assert confidence == "low"

    def test_score_clamped_at_100(self):
        extracted = make_extracted(
            phones=["+12125551234"],
            business_name="Joe's Pizza",
            address="123 Main St New York NY",
            socials={"instagram": "@joespizza"},
        )
        evidence = make_evidence(
            phones=["+12125551234"],
            name="Joe's Pizza",
            address="123 Main St New York NY",
            socials={"instagram": "@joespizza"},
        )
        score, confidence = score_candidate(extracted, evidence)
        assert score <= 100

    def test_score_clamped_at_0(self):
        extracted = make_extracted(phones=["+12125551234"])
        evidence = make_evidence(phones=["+10000000001"])
        score, _ = score_candidate(extracted, evidence)
        assert score >= 0

    def test_no_phones_no_conflict(self):
        extracted = make_extracted(business_name="Joe's Pizza")
        evidence = make_evidence(name="Joe's Pizza")
        score, confidence = score_candidate(extracted, evidence)
        # Name match only: +20
        assert score >= 20

    def test_address_overlap(self):
        score = address_token_overlap("123 Main St New York NY 10001", "123 Main Street New York")
        assert score > 0

    def test_social_match(self):
        assert social_handle_match({"instagram": "@joespizza"}, {"instagram": "@joespizza"}) is True
        assert social_handle_match({"instagram": "@joespizza"}, {"instagram": "@different"}) is False


class TestConfidenceBuckets:
    def test_high_confidence(self):
        extracted = make_extracted(
            phones=["+12125551234"],
            business_name="Test Business",
            address="123 Test St",
            socials={"instagram": "@test"},
        )
        evidence = make_evidence(
            phones=["+12125551234"],
            name="Test Business",
            address="123 Test St",
            socials={"instagram": "@test"},
        )
        _, confidence = score_candidate(extracted, evidence)
        assert confidence == "high"

    def test_medium_confidence(self):
        extracted = make_extracted(phones=["+12125551234"])
        evidence = make_evidence(phones=["+12125551234"])
        _, confidence = score_candidate(extracted, evidence)
        # Only phone match: 60 -> medium
        assert confidence == "medium"

    def test_low_confidence(self):
        extracted = make_extracted(business_name="Test")
        evidence = make_evidence(name="Something Different")
        _, confidence = score_candidate(extracted, evidence)
        assert confidence == "low"
