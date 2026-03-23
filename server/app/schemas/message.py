from datetime import datetime
from typing import Dict, Optional

from pydantic import BaseModel, ConfigDict


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    direction: str
    channel: str
    to_value: str
    from_value: str
    body: str
    status: str
    provider_message_id: Optional[str] = None
    created_at: datetime


class SMSDraftOut(BaseModel):
    to: Optional[str] = None
    from_: str
    body: str
    template_vars: Dict[str, str] = {}


class SendSMSRequest(BaseModel):
    body: str
    to: str
