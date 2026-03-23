import enum
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.models.base import Base, new_uuid, utcnow


class MessageDirection(str, enum.Enum):
    outbound = "outbound"
    inbound = "inbound"


class MessageStatus(str, enum.Enum):
    queued = "queued"
    sent = "sent"
    delivered = "delivered"
    failed = "failed"
    replied = "replied"


class MessageChannel(str, enum.Enum):
    sms = "sms"
    email = "email"


class Message(Base):
    __tablename__ = "messages"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    lead_id = Column(UUID(as_uuid=False), ForeignKey("leads.id"), nullable=False)
    direction = Column(Enum(MessageDirection, name="messagedirection"), nullable=False)
    channel = Column(Enum(MessageChannel, name="messagechannel"), nullable=False)
    to_value = Column(String(255), nullable=False)
    from_value = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    status = Column(
        Enum(MessageStatus, name="messagestatus"),
        nullable=False,
        default=MessageStatus.queued,
    )
    provider_message_id = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    lead = relationship("Lead", back_populates="messages")
