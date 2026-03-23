from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.models.base import Base, new_uuid, utcnow


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    user_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    lead_id = Column(UUID(as_uuid=False), ForeignKey("leads.id"), nullable=True)
    action = Column(String(100), nullable=False)
    metadata_json = Column(JSONB, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    user = relationship("User", back_populates="audit_logs", foreign_keys=[user_id])
    lead = relationship("Lead", back_populates="audit_logs", foreign_keys=[lead_id])
