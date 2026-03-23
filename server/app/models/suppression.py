from sqlalchemy import Column, String, Text, DateTime
from sqlalchemy.dialects.postgresql import UUID
from app.models.base import Base, new_uuid, utcnow


class Suppression(Base):
    __tablename__ = "suppression"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    channel = Column(String(50), nullable=False)  # "sms" | "email"
    value = Column(String(255), nullable=False, index=True)  # normalized phone or email
    reason = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
