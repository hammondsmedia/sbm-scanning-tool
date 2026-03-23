import enum
from sqlalchemy import Column, String, Integer, Float, DateTime, ForeignKey, Enum, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.models.base import Base, new_uuid, utcnow


class Confidence(str, enum.Enum):
    high = "high"
    medium = "medium"
    low = "low"


class CandidateSite(Base):
    __tablename__ = "candidate_sites"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    lead_id = Column(UUID(as_uuid=False), ForeignKey("leads.id"), nullable=False)
    url = Column(Text, nullable=False)
    source_type = Column(String(50), nullable=False, default="search")  # places/search/manual
    score = Column(Integer, nullable=False, default=0)
    confidence = Column(
        Enum(Confidence, name="confidence"),
        nullable=False,
        default=Confidence.low,
    )
    evidence_json = Column(JSONB, nullable=True)
    extracted_site_json = Column(JSONB, nullable=True)
    # Logo similarity placeholders (future use)
    logo_crop_url = Column(Text, nullable=True)
    candidate_logo_urls = Column(JSONB, nullable=True)
    similarity_score = Column(Float, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    lead = relationship("Lead", back_populates="candidate_sites", foreign_keys=[lead_id])
