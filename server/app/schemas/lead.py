from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ExtractedInfo(BaseModel):
    name: Optional[str] = None
    phones: List[str] = []
    urls: List[str] = []
    emails: List[str] = []
    address: Optional[str] = None
    socials: Dict[str, str] = {}


class EvidenceJson(BaseModel):
    phones: List[str] = []
    name: Optional[str] = None
    address: Optional[str] = None
    socials: Dict[str, str] = {}
    bullets: List[str] = []


class CandidateSiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    url: str
    source_type: str
    score: int
    confidence: str
    evidence_json: Optional[Dict[str, Any]] = None
    extracted_site_json: Optional[Dict[str, Any]] = None
    created_at: datetime


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    status: str
    status_detail: Optional[str] = None
    image_url: Optional[str] = None
    extracted_json: Optional[Dict[str, Any]] = None
    edited_json: Optional[Dict[str, Any]] = None
    chosen_candidate_id: Optional[str] = None
    do_not_contact: bool
    candidate_sites: List[CandidateSiteOut] = []


class LeadListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime
    status: str
    image_url: Optional[str] = None
    do_not_contact: bool

    @property
    def extracted_name(self) -> Optional[str]:
        return None  # Populated manually in router


class LeadListOutFull(BaseModel):
    id: str
    created_at: datetime
    status: str
    image_url: Optional[str] = None
    extracted_name: Optional[str] = None
    do_not_contact: bool


class LeadPatch(BaseModel):
    edited_json: Optional[ExtractedInfo] = None


class ApproveRequest(BaseModel):
    chosen_candidate_id: Optional[str] = None
    action: str  # "approve" or "reject"
