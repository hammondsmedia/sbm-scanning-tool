import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.lead import Lead
from app.models.message import Message, MessageChannel, MessageDirection, MessageStatus
from app.models.suppression import Suppression
from app.services.twilio_svc import get_twilio_service

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/twilio")
async def twilio_webhook(
    request: Request,
    db: Session = Depends(get_db),
):
    """Handle incoming Twilio webhooks (inbound SMS)."""
    # Parse form body
    form_data = await request.form()
    params = dict(form_data)

    # Validate Twilio signature
    twilio = get_twilio_service()
    if twilio and settings.is_production:
        signature = request.headers.get("X-Twilio-Signature", "")
        url = str(request.url)
        if not twilio.validate_webhook(url, params, signature):
            logger.warning("Invalid Twilio webhook signature")
            raise HTTPException(status_code=403, detail="Invalid webhook signature")

    from_number = params.get("From", "")
    to_number = params.get("To", "")
    body = params.get("Body", "").strip()
    message_sid = params.get("MessageSid", "")

    logger.info(f"Inbound SMS from {from_number}: {body[:50]}")

    # Find lead by phone number (look in existing messages for this number)
    lead_id = _find_lead_by_phone(db, from_number)

    # Create inbound message row
    message = Message(
        lead_id=lead_id,
        direction=MessageDirection.inbound.value,
        channel=MessageChannel.sms.value,
        to_value=to_number,
        from_value=from_number,
        body=body,
        status=MessageStatus.replied.value,
        provider_message_id=message_sid,
    ) if lead_id else None

    if not lead_id:
        # Still log it but without a lead association
        logger.info(f"Inbound SMS from unknown number {from_number}, no lead found")
    else:
        db.add(message)

    # Check STOP keywords
    if twilio and twilio.is_stop_keyword(body):
        _handle_stop(db, from_number, lead_id, params)

    db.commit()

    # Return empty TwiML response
    return Response(
        content="<?xml version='1.0' encoding='UTF-8'?><Response></Response>",
        media_type="application/xml",
    )


def _find_lead_id_by_outbound(db: Session, from_number: str) -> Optional[str]:
    """Find lead ID by looking for outbound messages sent to this number."""
    msg = (
        db.query(Message)
        .filter(
            Message.direction == MessageDirection.outbound.value,
            Message.to_value == from_number,
        )
        .order_by(Message.created_at.desc())
        .first()
    )
    return msg.lead_id if msg else None


def _find_lead_by_phone(db: Session, phone: str) -> Optional[str]:
    """Find the most recent lead associated with a phone number."""
    # Check outbound messages sent to this number
    lead_id = _find_lead_id_by_outbound(db, phone)
    if lead_id:
        return lead_id

    # Check extracted/edited fields in leads
    from sqlalchemy import text
    result = db.execute(
        text(
            "SELECT id FROM leads WHERE "
            "extracted_json->'phones' ? :phone OR "
            "edited_json->'phones' ? :phone "
            "ORDER BY created_at DESC LIMIT 1"
        ),
        {"phone": phone},
    ).fetchone()

    return result[0] if result else None


def _handle_stop(db: Session, from_number: str, lead_id: Optional[str], params: dict):
    """Handle STOP/opt-out message."""
    # Add to suppression list
    existing = db.query(Suppression).filter(
        Suppression.channel == "sms",
        Suppression.value == from_number,
    ).first()

    if not existing:
        suppression = Suppression(
            channel="sms",
            value=from_number,
            reason="Replied STOP",
        )
        db.add(suppression)
        logger.info(f"Added {from_number} to suppression list")

    # Set lead do_not_contact
    if lead_id:
        lead = db.query(Lead).filter(Lead.id == lead_id).first()
        if lead:
            lead.do_not_contact = True

        # Audit log
        audit = AuditLog(
            lead_id=lead_id,
            action="suppressed",
            metadata_json={
                "phone": from_number,
                "reason": "STOP reply",
                "twilio_params": {k: v for k, v in params.items() if k in ("From", "Body", "MessageSid")},
            },
        )
        db.add(audit)
