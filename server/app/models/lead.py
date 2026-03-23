import enum
from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.models.base import Base, new_uuid, utcnow


class LeadStatus(str, enum.Enum):
    pending = "pending"
    ocr_processing = "ocr_processing"
    ocr_complete = "ocr_complete"
    enriching = "enriching"
    enrichment_complete = "enrichment_complete"
    approved = "approved"
    rejected = "rejected"
    error = "error"


class Lead(Base):
    __tablename__ = "leads"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    created_by = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    status = Column(
        Enum(LeadStatus, name="leadstatus"),
        nullable=False,
        default=LeadStatus.pending,
    )
    status_detail = Column(Text, nullable=True)
    image_url = Column(Text, nullable=True)
    raw_ocr_text = Column(Text, nullable=True)
    extracted_json = Column(JSONB, nullable=True)
    edited_json = Column(JSONB, nullable=True)
    chosen_candidate_id = Column(
        UUID(as_uuid=False),
        ForeignKey("candidate_sites.id", use_alter=True, name="fk_lead_chosen_candidate"),
        nullable=True,
    )
    do_not_contact = Column(Boolean, nullable=False, default=False)

    creator = relationship("User", back_populates="leads", foreign_keys=[created_by])
    candidate_sites = relationship(
        "CandidateSite",
        back_populates="lead",
        foreign_keys="CandidateSite.lead_id",
        cascade="all, delete-orphan",
    )
    messages = relationship("Message", back_populates="lead", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="lead", foreign_keys="AuditLog.lead_id")
    chosen_candidate = relationship(
        "CandidateSite",
        foreign_keys=[chosen_candidate_id],
        post_update=True,
    )
