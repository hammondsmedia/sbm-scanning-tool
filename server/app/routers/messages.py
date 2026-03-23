import logging
from datetime import date, datetime, timezone
from typing import List

import redis
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user
from app.models.audit_log import AuditLog
from app.models.lead import Lead, LeadStatus
from app.models.message import Message, MessageChannel, MessageDirection, MessageStatus
from app.models.suppression import Suppression
from app.models.user import User
from app.schemas.message import MessageOut, SMSDraftOut, SendSMSRequest
from app.services.twilio_svc import get_twilio_service

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/leads/{lead_id}", tags=["messages"])


def _get_redis():
    import redis as redis_lib
    return redis_lib.from_url(settings.redis_url, decode_responses=True)


def _check_suppressed(db: Session, phone: str) -> bool:
    return db.query(Suppression).filter(
        Suppression.channel == "sms",
        Suppression.value == phone,
    ).first() is not None


def _check_rate_limit(user_id: str) -> tuple[bool, str]:
    """Check rate limits. Returns (is_allowed, reason)."""
    try:
        r = _get_redis()
        today = date.today().isoformat()

        global_key = f"rate:global:{today}"
        user_key = f"rate:user:{user_id}:{today}"

        global_count = int(r.get(global_key) or 0)
        user_count = int(r.get(user_key) or 0)

        if global_count >= settings.global_daily_sms_limit:
            return False, f"Global daily SMS limit ({settings.global_daily_sms_limit}) reached"

        if user_count >= settings.user_daily_sms_limit:
            return False, f"Your daily SMS limit ({settings.user_daily_sms_limit}) reached"

        return True, ""
    except Exception as e:
        logger.warning(f"Redis rate limit check failed: {e}, allowing send")
        return True, ""


def _increment_rate_limit(user_id: str):
    """Increment rate limit counters."""
    try:
        r = _get_redis()
        today = date.today().isoformat()
        global_key = f"rate:global:{today}"
        user_key = f"rate:user:{user_id}:{today}"
        pipe = r.pipeline()
        pipe.incr(global_key)
        pipe.expire(global_key, 86400)
        pipe.incr(user_key)
        pipe.expire(user_key, 86400)
        pipe.execute()
    except Exception as e:
        logger.warning(f"Redis rate limit increment failed: {e}")


def _build_sms_template(lead: Lead) -> str:
    effective = lead.edited_json or lead.extracted_json or {}
    name = effective.get("name", "")
    greeting = f"Hi {name}," if name else "Hi there,"
    return (
        f"{greeting} I'm reaching out from {settings.agency_name}. "
        f"We help local businesses grow their online presence and attract more customers. "
        f"We'd love to connect and share how we can help your business thrive. "
        f"Learn more at {settings.agency_url} or reply to this message.\n\n"
        f"Reply STOP to opt out."
    )


@router.post("/draft-sms", response_model=SMSDraftOut)
def draft_sms(
    lead_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate an SMS draft for a lead."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    effective = lead.edited_json or lead.extracted_json or {}
    phones = effective.get("phones", [])
    to_phone = phones[0] if phones else None

    body = _build_sms_template(lead)

    return SMSDraftOut(
        to=to_phone,
        from_=settings.twilio_from_number or "Unknown",
        body=body,
        template_vars={
            "business_name": effective.get("name", ""),
            "agency_name": settings.agency_name,
            "agency_url": settings.agency_url,
        },
    )


@router.post("/send-sms", response_model=MessageOut, status_code=201)
def send_sms(
    lead_id: str,
    req: SendSMSRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Send an SMS to a lead. Requires lead to be in approved status."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    # Must be approved
    if lead.status != LeadStatus.approved.value:
        raise HTTPException(
            status_code=400,
            detail=f"Lead must be approved before sending SMS. Current status: {lead.status}",
        )

    # Check do_not_contact
    if lead.do_not_contact:
        raise HTTPException(status_code=400, detail="Lead has opted out of contact (do_not_contact=true)")

    # Check suppression
    if _check_suppressed(db, req.to):
        raise HTTPException(status_code=400, detail=f"Number {req.to} is on suppression list")

    # Check rate limits
    allowed, reason = _check_rate_limit(current_user.id)
    if not allowed:
        raise HTTPException(status_code=429, detail=reason)

    # Validate SMS body includes opt-out line
    if "stop" not in req.body.lower() and "opt out" not in req.body.lower():
        raise HTTPException(
            status_code=400,
            detail="SMS body must include opt-out instruction ('Reply STOP to opt out.')",
        )

    # Get Twilio service
    twilio = get_twilio_service()
    if not twilio:
        raise HTTPException(status_code=503, detail="SMS service not configured")

    # Create message row (queued)
    message = Message(
        lead_id=lead_id,
        direction=MessageDirection.outbound.value,
        channel=MessageChannel.sms.value,
        to_value=req.to,
        from_value=settings.twilio_from_number or "",
        body=req.body,
        status=MessageStatus.queued.value,
    )
    db.add(message)
    db.commit()
    db.refresh(message)

    # Send via Twilio
    try:
        result = twilio.send_sms(req.to, req.body)
        message.status = MessageStatus.sent.value
        message.provider_message_id = result.get("sid")
        db.commit()

        # Increment rate limit
        _increment_rate_limit(current_user.id)

        # Audit log
        audit = AuditLog(
            user_id=current_user.id,
            lead_id=lead_id,
            action="sms_sent",
            metadata_json={
                "to": req.to,
                "message_id": message.id,
                "provider_sid": result.get("sid"),
            },
        )
        db.add(audit)
        db.commit()

    except Exception as e:
        message.status = MessageStatus.failed.value
        message.provider_message_id = None
        db.commit()

        audit = AuditLog(
            user_id=current_user.id,
            lead_id=lead_id,
            action="sms_failed",
            metadata_json={"to": req.to, "error": str(e)},
        )
        db.add(audit)
        db.commit()

        raise HTTPException(status_code=502, detail=f"SMS send failed: {str(e)}")

    db.refresh(message)
    return message


@router.get("/messages", response_model=List[MessageOut])
def get_messages(
    lead_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get all messages for a lead."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    messages = (
        db.query(Message)
        .filter(Message.lead_id == lead_id)
        .order_by(Message.created_at.asc())
        .all()
    )
    return messages
