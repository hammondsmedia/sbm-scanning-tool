import logging
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse, urlencode

import requests
from bs4 import BeautifulSoup

from app.services.ocr import OCRResult, normalize_phone

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 10
MAX_PAGES_PER_CANDIDATE = 5
MAX_HTML_BYTES = 2 * 1024 * 1024  # 2MB


# ---------------------------------------------------------------------------
# URL Normalization
# ---------------------------------------------------------------------------

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "referrer", "source", "fbclid", "gclid", "mc_cid", "mc_eid",
}


def normalize_url(url: str) -> str:
    """Remove tracking params, canonicalize scheme/host."""
    try:
        parsed = urlparse(url)
        scheme = "https"
        netloc = parsed.netloc.lower().lstrip("www.")
        path = parsed.path.rstrip("/") or "/"
        # Remove tracking query params
        if parsed.query:
            params = [
                p for p in parsed.query.split("&")
                if "=" in p and p.split("=")[0].lower() not in TRACKING_PARAMS
            ]
            query = "&".join(params)
        else:
            query = ""
        result = f"{scheme}://{netloc}{path}"
        if query:
            result += f"?{query}"
        return result
    except Exception:
        return url


# ---------------------------------------------------------------------------
# Fuzzy name matching (pure Python)
# ---------------------------------------------------------------------------

def _tokenize(s: str) -> List[str]:
    return sorted(re.sub(r"[^a-z0-9\s]", "", s.lower()).split())


def token_sort_ratio(s1: str, s2: str) -> float:
    """Token sort ratio: sort tokens, join, compute character-level similarity."""
    if not s1 or not s2:
        return 0.0
    t1 = " ".join(_tokenize(s1))
    t2 = " ".join(_tokenize(s2))
    return _levenshtein_ratio(t1, t2)


def _levenshtein_ratio(s1: str, s2: str) -> float:
    if s1 == s2:
        return 1.0
    len1, len2 = len(s1), len(s2)
    if len1 == 0 or len2 == 0:
        return 0.0
    matrix = [[0] * (len2 + 1) for _ in range(len1 + 1)]
    for i in range(len1 + 1):
        matrix[i][0] = i
    for j in range(len2 + 1):
        matrix[0][j] = j
    for i in range(1, len1 + 1):
        for j in range(1, len2 + 1):
            cost = 0 if s1[i - 1] == s2[j - 1] else 1
            matrix[i][j] = min(
                matrix[i - 1][j] + 1,
                matrix[i][j - 1] + 1,
                matrix[i - 1][j - 1] + cost,
            )
    distance = matrix[len1][len2]
    return 1.0 - distance / max(len1, len2)


# ---------------------------------------------------------------------------
# Scoring
# ---------------------------------------------------------------------------

def phone_exact_match(phones1: List[str], phones2: List[str]) -> bool:
    if not phones1 or not phones2:
        return False
    set1 = set(phones1)
    set2 = set(phones2)
    return bool(set1 & set2)


def name_fuzzy_match(name1: Optional[str], name2: Optional[str], threshold: float = 0.75) -> bool:
    if not name1 or not name2:
        return False
    return token_sort_ratio(name1, name2) >= threshold


def address_token_overlap(addr1: Optional[str], addr2: Optional[str]) -> int:
    """Return score 0-15 based on token overlap between address strings."""
    if not addr1 or not addr2:
        return 0
    tokens1 = set(re.sub(r"[^a-z0-9]", " ", addr1.lower()).split())
    tokens2 = set(re.sub(r"[^a-z0-9]", " ", addr2.lower()).split())
    # Remove common stop words
    stops = {"suite", "ste", "unit", "#", "the", "a", "an", "and", "of"}
    tokens1 -= stops
    tokens2 -= stops
    if not tokens1 or not tokens2:
        return 0
    overlap = len(tokens1 & tokens2)
    if overlap >= 3:
        return 15
    elif overlap >= 2:
        return 10
    elif overlap >= 1:
        return 5
    return 0


def social_handle_match(socials1: Dict[str, str], socials2: Dict[str, str]) -> bool:
    if not socials1 or not socials2:
        return False
    for platform, handle1 in socials1.items():
        handle2 = socials2.get(platform)
        if handle2:
            h1 = handle1.lower().lstrip("@")
            h2 = handle2.lower().lstrip("@")
            if h1 == h2:
                return True
    return False


def score_candidate(extracted: OCRResult, evidence: "EvidenceResult") -> Tuple[int, str]:
    """Compute score 0-100 and confidence bucket for a candidate."""
    score = 0
    bullets = []

    # Phone exact match: +60
    if extracted.phones and evidence.phones:
        if phone_exact_match(extracted.phones, evidence.phones):
            score += 60
            bullets.append("Phone number matches site")
        else:
            # Phone present in both but no match = conflict penalty
            score -= 50
            bullets.append("Phone conflict: different numbers found")

    # Name fuzzy match: +20
    if extracted.business_name and evidence.name:
        ratio = token_sort_ratio(extracted.business_name, evidence.name)
        if ratio >= 0.75:
            score += 20
            bullets.append(f"Business name matches ({int(ratio*100)}%)")

    # Address overlap: +15
    addr_score = address_token_overlap(extracted.address, evidence.address)
    if addr_score > 0:
        score += addr_score
        bullets.append("Address tokens match")

    # Social match: +15
    if social_handle_match(extracted.socials, evidence.socials):
        score += 15
        bullets.append("Social media handle matches")

    # Clamp 0-100
    score = max(0, min(100, score))

    if score >= 80:
        confidence = "high"
    elif score >= 55:
        confidence = "medium"
    else:
        confidence = "low"

    # Store bullets in evidence
    evidence.bullets = bullets

    return score, confidence


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class ScrapedData:
    url: str = ""
    title: str = ""
    description: str = ""
    phones: List[str] = field(default_factory=list)
    emails: List[str] = field(default_factory=list)
    address: Optional[str] = None
    name: Optional[str] = None
    socials: Dict[str, str] = field(default_factory=dict)
    pages_fetched: int = 0


@dataclass
class EvidenceResult:
    url: str = ""
    source_type: str = "search"
    phones: List[str] = field(default_factory=list)
    emails: List[str] = field(default_factory=list)
    address: Optional[str] = None
    name: Optional[str] = None
    socials: Dict[str, str] = field(default_factory=dict)
    bullets: List[str] = field(default_factory=list)
    raw_scraped: Optional[ScrapedData] = None

    def to_evidence_json(self) -> dict:
        return {
            "phones": self.phones,
            "name": self.name,
            "address": self.address,
            "socials": self.socials,
            "bullets": self.bullets,
        }

    def to_extracted_site_json(self) -> dict:
        if not self.raw_scraped:
            return {}
        return {
            "title": self.raw_scraped.title,
            "description": self.raw_scraped.description,
            "phones": self.raw_scraped.phones,
            "emails": self.raw_scraped.emails,
        }


@dataclass
class CandidateResult:
    url: str
    source_type: str
    score: int = 0
    confidence: str = "low"
    evidence: Optional[EvidenceResult] = None


# ---------------------------------------------------------------------------
# HTML Scraping
# ---------------------------------------------------------------------------

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; SBMBot/1.0; +https://sbmagency.com/bot)",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9",
}


def _fetch_html(url: str, max_bytes: int = MAX_HTML_BYTES) -> Optional[str]:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, stream=True)
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "")
        if "text/html" not in content_type and "text/plain" not in content_type:
            return None
        chunks = []
        total = 0
        for chunk in resp.iter_content(chunk_size=8192, decode_unicode=False):
            total += len(chunk)
            if total > max_bytes:
                break
            chunks.append(chunk)
        raw_bytes = b"".join(chunks)
        return raw_bytes.decode("utf-8", errors="replace")
    except Exception as e:
        logger.debug(f"Failed to fetch {url}: {e}")
        return None


def _extract_from_html(html: str, base_url: str) -> ScrapedData:
    from app.services.ocr import extract_phones, extract_emails, extract_address, extract_socials

    data = ScrapedData(url=base_url)
    try:
        soup = BeautifulSoup(html, "lxml")

        # Remove script/style tags
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()

        text = soup.get_text(separator="\n", strip=True)

        # Title
        title_tag = soup.find("title")
        data.title = title_tag.get_text(strip=True)[:200] if title_tag else ""

        # Meta description
        meta_desc = soup.find("meta", attrs={"name": re.compile("description", re.I)})
        if meta_desc and meta_desc.get("content"):
            data.description = meta_desc["content"][:500]

        # Business name: try og:site_name, og:title, h1
        og_site = soup.find("meta", property="og:site_name")
        if og_site and og_site.get("content"):
            data.name = og_site["content"].strip()
        elif not data.name:
            og_title = soup.find("meta", property="og:title")
            if og_title and og_title.get("content"):
                data.name = og_title["content"].strip()[:100]
        if not data.name:
            h1 = soup.find("h1")
            if h1:
                data.name = h1.get_text(strip=True)[:100]

        # Extract from text
        data.phones = extract_phones(text)
        data.emails = extract_emails(text)
        data.address = extract_address(text)
        data.socials = extract_socials(text)

        # Also check for tel: links
        for a in soup.find_all("a", href=re.compile(r"^tel:")):
            phone = normalize_phone(a["href"].replace("tel:", "").strip())
            if phone and phone not in data.phones:
                data.phones.append(phone)

    except Exception as e:
        logger.debug(f"Error parsing HTML from {base_url}: {e}")

    return data


def scrape_site(url: str, max_pages: int = MAX_PAGES_PER_CANDIDATE) -> ScrapedData:
    """Scrape a website for contact information."""
    visited = set()
    aggregated = ScrapedData(url=url)

    pages_to_try = [url]
    # Add common contact pages
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    for path in ["/contact", "/contact-us", "/about", "/about-us"]:
        contact_url = base + path
        if contact_url not in pages_to_try:
            pages_to_try.append(contact_url)

    pages_fetched = 0
    for page_url in pages_to_try[:max_pages]:
        if page_url in visited:
            continue
        visited.add(page_url)

        html = _fetch_html(page_url)
        if not html:
            continue

        pages_fetched += 1
        page_data = _extract_from_html(html, page_url)

        # Merge data (aggregate phones, prefer non-empty fields)
        for phone in page_data.phones:
            if phone not in aggregated.phones:
                aggregated.phones.append(phone)
        for email in page_data.emails:
            if email not in aggregated.emails:
                aggregated.emails.append(email)
        if not aggregated.title and page_data.title:
            aggregated.title = page_data.title
        if not aggregated.name and page_data.name:
            aggregated.name = page_data.name
        if not aggregated.address and page_data.address:
            aggregated.address = page_data.address
        if not aggregated.description and page_data.description:
            aggregated.description = page_data.description
        aggregated.socials.update(page_data.socials)

    aggregated.pages_fetched = pages_fetched
    return aggregated


# ---------------------------------------------------------------------------
# EnrichmentService
# ---------------------------------------------------------------------------

class EnrichmentService:
    def __init__(self, google_maps_key: Optional[str] = None, serpapi_key: Optional[str] = None):
        self.google_maps_key = google_maps_key
        self.serpapi_key = serpapi_key
        self._gmaps = None

    def _get_gmaps(self):
        if self._gmaps is None and self.google_maps_key:
            import googlemaps
            self._gmaps = googlemaps.Client(key=self.google_maps_key)
        return self._gmaps

    def places_lookup(self, phone: Optional[str], name: Optional[str]) -> List[dict]:
        """Look up business via Google Places API."""
        gmaps = self._get_gmaps()
        if not gmaps:
            return []

        results = []
        try:
            # Try find_place with phone number
            if phone:
                response = gmaps.find_place(
                    input=phone,
                    input_type="phonenumber",
                    fields=["name", "formatted_address", "website", "formatted_phone_number", "place_id"],
                )
                for candidate in response.get("candidates", []):
                    website = candidate.get("website", "")
                    if website:
                        results.append({
                            "url": website,
                            "name": candidate.get("name", ""),
                            "address": candidate.get("formatted_address", ""),
                            "phone": candidate.get("formatted_phone_number", ""),
                            "source": "places",
                        })

            # Text search with name
            if name and len(results) < 3:
                response = gmaps.places(
                    query=name,
                    fields=None,
                )
                for place in response.get("results", [])[:3]:
                    place_id = place.get("place_id")
                    if place_id:
                        try:
                            details = gmaps.place(
                                place_id=place_id,
                                fields=["website", "name", "formatted_address", "formatted_phone_number"],
                            )
                            result = details.get("result", {})
                            website = result.get("website", "")
                            if website and website not in [r["url"] for r in results]:
                                results.append({
                                    "url": website,
                                    "name": result.get("name", ""),
                                    "address": result.get("formatted_address", ""),
                                    "phone": result.get("formatted_phone_number", ""),
                                    "source": "places",
                                })
                        except Exception as e:
                            logger.debug(f"Places detail error: {e}")
        except Exception as e:
            logger.warning(f"Google Places error: {e}")

        return results

    def serp_search(self, query: str) -> List[dict]:
        """Search web using SerpAPI."""
        if not self.serpapi_key:
            return []

        try:
            resp = requests.get(
                "https://serpapi.com/search",
                params={
                    "q": query,
                    "api_key": self.serpapi_key,
                    "num": 5,
                    "gl": "us",
                    "hl": "en",
                },
                timeout=REQUEST_TIMEOUT,
            )
            resp.raise_for_status()
            data = resp.json()
            results = []
            for r in data.get("organic_results", [])[:5]:
                url = r.get("link", "")
                if url:
                    results.append({
                        "url": url,
                        "title": r.get("title", ""),
                        "snippet": r.get("snippet", ""),
                        "source": "search",
                    })
            return results
        except Exception as e:
            logger.warning(f"SerpAPI error for query '{query}': {e}")
            return []

    def find_candidates(self, extracted: OCRResult) -> List[dict]:
        """Find candidate URLs from Places + SerpAPI."""
        all_candidates = []
        seen_urls = set()

        def add_candidate(url: str, source: str, extra: dict = None):
            norm_url = normalize_url(url)
            if norm_url in seen_urls:
                return
            seen_urls.add(norm_url)
            candidate = {"url": norm_url, "source_type": source}
            if extra:
                candidate.update(extra)
            all_candidates.append(candidate)

        # Google Places lookup
        phone = extracted.phones[0] if extracted.phones else None
        places_results = self.places_lookup(phone, extracted.business_name)
        for r in places_results:
            add_candidate(r["url"], "places", {
                "name": r.get("name"),
                "address": r.get("address"),
                "phone": r.get("phone"),
            })

        # SerpAPI: phone number query
        if phone:
            results = self.serp_search(f'"{phone}"')
            for r in results:
                add_candidate(r["url"], "search")

        # SerpAPI: business name + keywords
        if extracted.business_name:
            query = extracted.business_name
            if extracted.address:
                # Try to extract city/state from address
                parts = extracted.address.split(",")
                if len(parts) >= 2:
                    query += f" {parts[-2].strip()}"
            results = self.serp_search(query)
            for r in results:
                add_candidate(r["url"], "search")

        return all_candidates[:8]  # Cap at 8 for verification

    def verify_candidate(self, url: str, extracted: OCRResult) -> EvidenceResult:
        """Scrape candidate site and build evidence."""
        evidence = EvidenceResult(url=url)
        try:
            scraped = scrape_site(url)
            evidence.phones = scraped.phones
            evidence.emails = scraped.emails
            evidence.address = scraped.address
            evidence.name = scraped.name
            evidence.socials = scraped.socials
            evidence.raw_scraped = scraped
        except Exception as e:
            logger.warning(f"Error verifying candidate {url}: {e}")
        return evidence

    def enrich(self, extracted: OCRResult, timeout_seconds: int = 55) -> List[CandidateResult]:
        """Full enrichment pipeline with timeout. Returns top 3 candidates."""
        candidates_raw = self.find_candidates(extracted)
        if not candidates_raw:
            logger.info("No candidates found")
            return []

        results = []
        deadline = time.time() + timeout_seconds

        for candidate_info in candidates_raw:
            if time.time() > deadline:
                logger.warning("Enrichment timeout reached, returning partial results")
                break

            url = candidate_info["url"]
            source_type = candidate_info.get("source_type", "search")

            # Use pre-populated info from Places as initial evidence
            evidence = EvidenceResult(url=url, source_type=source_type)
            if candidate_info.get("phone"):
                normed = normalize_phone(candidate_info["phone"])
                if normed:
                    evidence.phones = [normed]
            if candidate_info.get("name"):
                evidence.name = candidate_info["name"]
            if candidate_info.get("address"):
                evidence.address = candidate_info["address"]

            # Scrape for more evidence
            try:
                scraped = scrape_site(url)
                # Merge with pre-populated
                for ph in scraped.phones:
                    if ph not in evidence.phones:
                        evidence.phones.append(ph)
                if not evidence.name and scraped.name:
                    evidence.name = scraped.name
                if not evidence.address and scraped.address:
                    evidence.address = scraped.address
                evidence.emails = scraped.emails
                evidence.socials.update(scraped.socials)
                evidence.raw_scraped = scraped
            except Exception as e:
                logger.debug(f"Scraping failed for {url}: {e}")

            score, confidence = score_candidate(extracted, evidence)
            results.append(CandidateResult(
                url=url,
                source_type=source_type,
                score=score,
                confidence=confidence,
                evidence=evidence,
            ))

        # Sort by score desc, return top 3
        results.sort(key=lambda x: x.score, reverse=True)
        return results[:3]


def get_enrichment_service() -> EnrichmentService:
    from app.config import get_settings
    settings = get_settings()
    return EnrichmentService(
        google_maps_key=settings.google_maps_api_key,
        serpapi_key=settings.serpapi_key,
    )
