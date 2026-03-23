import json
import logging
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import phonenumbers

logger = logging.getLogger(__name__)

STOP_KEYWORDS = {"stop", "unsubscribe", "cancel", "quit", "end", "optout", "opt-out"}


@dataclass
class OCRResult:
    raw_text: str = ""
    business_name: Optional[str] = None
    phones: List[str] = field(default_factory=list)
    urls: List[str] = field(default_factory=list)
    emails: List[str] = field(default_factory=list)
    address: Optional[str] = None
    socials: Dict[str, str] = field(default_factory=dict)
    confidence_metadata: Dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.business_name,
            "phones": self.phones,
            "urls": self.urls,
            "emails": self.emails,
            "address": self.address,
            "socials": self.socials,
        }


def normalize_phone(raw: str, default_region: str = "US") -> Optional[str]:
    """Normalize a phone number to E.164 format."""
    # Strip common non-digit characters except + at start
    cleaned = re.sub(r"[^\d+]", "", raw)
    if not cleaned:
        return None
    # Ensure + is only at start
    cleaned = "+" + cleaned.lstrip("+") if cleaned.startswith("+") else cleaned
    try:
        parsed = phonenumbers.parse(cleaned, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except phonenumbers.phonenumberutil.NumberParseException:
        pass
    # Try with region prefix
    try:
        parsed = phonenumbers.parse(raw, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except Exception:
        pass
    return None


def extract_phones(text: str) -> List[str]:
    """Extract and normalize phone numbers from text."""
    phone_pattern = re.compile(
        r"(?:\+?1[-.\s]?)?"
        r"(?:\(?\d{3}\)?[-.\s]?)"
        r"\d{3}[-.\s]?\d{4}"
    )
    raw_phones = phone_pattern.findall(text)
    normalized = []
    seen = set()
    for raw in raw_phones:
        normed = normalize_phone(raw.strip())
        if normed and normed not in seen:
            normalized.append(normed)
            seen.add(normed)
    return normalized


def extract_urls(text: str) -> List[str]:
    """Extract URLs from text."""
    url_pattern = re.compile(
        r"(?:https?://)?(?:www\.)?"
        r"[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?"
        r"(?:\.[a-zA-Z]{2,})+"
        r"(?:/[^\s,;\"'<>()]*)?"
    )
    urls = []
    seen = set()
    for match in url_pattern.finditer(text):
        url = match.group(0).strip().rstrip(".,;")
        # Filter out obvious false positives
        if len(url) < 4 or url.count(".") == 0:
            continue
        if not url.startswith("http"):
            url = "https://" + url
        if url not in seen:
            urls.append(url)
            seen.add(url)
    return urls


def extract_emails(text: str) -> List[str]:
    """Extract email addresses from text."""
    email_pattern = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
    emails = list(set(email_pattern.findall(text.lower())))
    return emails


def extract_socials(text: str) -> Dict[str, str]:
    """Extract social media handles from text."""
    socials = {}
    text_lower = text.lower()

    # Instagram
    ig_patterns = [
        r"(?:instagram|ig|insta)[:\s@]*@?([\w.]+)",
        r"instagram\.com/([\w.]+)",
        r"@([\w.]+)\s*(?:\(instagram\)|ig)",
    ]
    for pattern in ig_patterns:
        match = re.search(pattern, text_lower)
        if match:
            handle = match.group(1).strip("@")
            if handle and len(handle) > 1:
                socials["instagram"] = "@" + handle
                break

    # Facebook
    fb_patterns = [
        r"(?:facebook|fb|face book)[:\s@]*@?([\w.]+)",
        r"facebook\.com/([\w.]+)",
    ]
    for pattern in fb_patterns:
        match = re.search(pattern, text_lower)
        if match:
            handle = match.group(1).strip("@")
            if handle and len(handle) > 1:
                socials["facebook"] = handle
                break

    # Twitter/X
    tw_patterns = [
        r"(?:twitter|x\.com)[:\s@]*@?([\w]+)",
        r"twitter\.com/([\w]+)",
    ]
    for pattern in tw_patterns:
        match = re.search(pattern, text_lower)
        if match:
            handle = match.group(1).strip("@")
            if handle and len(handle) > 1:
                socials["twitter"] = "@" + handle
                break

    return socials


def extract_address(text: str) -> Optional[str]:
    """Extract address snippet from text."""
    address_pattern = re.compile(
        r"\d{1,5}\s+[A-Za-z0-9\s,\.#]+(?:St|Ave|Blvd|Dr|Rd|Ln|Way|Pkwy|Ct|Pl|Hwy|Route|Rt|Ste|Suite|Unit|#)\b"
        r"[^,\n]*(?:,\s*[A-Za-z]+(?:\s+[A-Za-z]+)?,?\s*(?:[A-Z]{2}\s*)?\d{5}(?:-\d{4})?)?",
        re.IGNORECASE,
    )
    match = address_pattern.search(text)
    if match:
        return match.group(0).strip()
    return None


def extract_business_name(raw_text: str, vision_annotations=None) -> Optional[str]:
    """Heuristic: use first meaningful line, or largest text block from Vision."""
    if vision_annotations:
        # Vision returns bounding poly data; largest bounding box = most prominent text
        try:
            texts = vision_annotations
            if len(texts) > 1:
                # texts[0] is full text; texts[1:] are individual words
                # Find the text block with largest bounding box area
                best_text = None
                best_area = 0
                for annotation in texts[1:]:
                    verts = annotation.bounding_poly.vertices
                    if len(verts) == 4:
                        w = abs(verts[1].x - verts[0].x)
                        h = abs(verts[2].y - verts[1].y)
                        area = w * h
                        if area > best_area and len(annotation.description) > 2:
                            best_area = area
                            best_text = annotation.description
                if best_text:
                    return best_text
        except Exception:
            pass

    # Fallback: first non-empty, non-phone, non-URL line
    lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
    for line in lines[:5]:  # Check first 5 lines
        if len(line) < 3 or len(line) > 60:
            continue
        if re.match(r"^[\d\s\-\+\(\)\.]+$", line):
            continue  # Skip phone-only lines
        if "http" in line.lower() or "www." in line.lower():
            continue  # Skip URL lines
        if "@" in line and "." in line:
            continue  # Skip email lines
        return line

    return None


def extract_structured_info(raw_text: str, vision_annotations=None) -> OCRResult:
    """Extract structured information from raw OCR text."""
    result = OCRResult(raw_text=raw_text)

    result.phones = extract_phones(raw_text)
    result.urls = extract_urls(raw_text)
    result.emails = extract_emails(raw_text)
    result.address = extract_address(raw_text)
    result.socials = extract_socials(raw_text)
    result.business_name = extract_business_name(raw_text, vision_annotations)

    return result


class OCRService:
    def __init__(self, credentials_json: Optional[str] = None):
        self.credentials_json = credentials_json
        self._client = None

    def _get_client(self):
        if self._client is None:
            from google.cloud import vision
            from google.oauth2 import service_account

            if self.credentials_json:
                try:
                    creds_dict = json.loads(self.credentials_json)
                    credentials = service_account.Credentials.from_service_account_info(
                        creds_dict,
                        scopes=["https://www.googleapis.com/auth/cloud-vision"],
                    )
                    self._client = vision.ImageAnnotatorClient(credentials=credentials)
                except Exception as e:
                    logger.error(f"Failed to init Vision client from JSON: {e}")
                    self._client = vision.ImageAnnotatorClient()
            else:
                # Use GOOGLE_APPLICATION_CREDENTIALS env var
                self._client = vision.ImageAnnotatorClient()
        return self._client

    def extract_text(self, image_content: bytes) -> OCRResult:
        """Run OCR on image bytes using Google Cloud Vision."""
        try:
            from google.cloud import vision

            client = self._get_client()
            image = vision.Image(content=image_content)
            response = client.text_detection(image=image, timeout=10)

            if response.error.message:
                logger.error(f"Vision API error: {response.error.message}")
                return OCRResult(raw_text="")

            annotations = response.text_annotations
            if not annotations:
                return OCRResult(raw_text="")

            raw_text = annotations[0].description if annotations else ""
            result = extract_structured_info(raw_text, annotations[1:] if len(annotations) > 1 else None)

            # Add confidence metadata
            result.confidence_metadata = {
                "text_annotation_count": len(annotations),
            }

            return result

        except ImportError:
            logger.error("google-cloud-vision not installed")
            return OCRResult(raw_text="[Vision API not available]")
        except Exception as e:
            logger.error(f"OCR error: {e}")
            return OCRResult(raw_text="")


def get_ocr_service() -> OCRService:
    from app.config import get_settings
    settings = get_settings()
    return OCRService(credentials_json=settings.google_cloud_vision_credentials_json)
