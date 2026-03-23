import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

STOP_KEYWORDS = frozenset(["stop", "unsubscribe", "cancel", "quit", "end", "optout", "opt-out"])


class TwilioService:
    def __init__(self, account_sid: str, auth_token: str, from_number: str):
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_number = from_number
        self._client = None
        self._validator = None

    def _get_client(self):
        if self._client is None:
            from twilio.rest import Client
            self._client = Client(self.account_sid, self.auth_token)
        return self._client

    def _get_validator(self):
        if self._validator is None:
            from twilio.request_validator import RequestValidator
            self._validator = RequestValidator(self.auth_token)
        return self._validator

    def send_sms(self, to: str, body: str) -> dict:
        """Send SMS via Twilio. Returns {sid, status}."""
        client = self._get_client()
        try:
            message = client.messages.create(
                to=to,
                from_=self.from_number,
                body=body,
            )
            return {
                "sid": message.sid,
                "status": message.status,
            }
        except Exception as e:
            logger.error(f"Twilio send_sms error to {to}: {e}")
            raise RuntimeError(f"SMS send failed: {str(e)}")

    def validate_webhook(self, url: str, params: dict, signature: str) -> bool:
        """Validate incoming Twilio webhook signature."""
        try:
            validator = self._get_validator()
            return validator.validate(url, params, signature)
        except Exception as e:
            logger.error(f"Twilio signature validation error: {e}")
            return False

    def is_stop_keyword(self, body: str) -> bool:
        """Check if message body is a STOP/opt-out keyword."""
        normalized = re.sub(r"[^a-z\-]", "", body.lower().strip())
        return normalized in STOP_KEYWORDS


def get_twilio_service() -> Optional[TwilioService]:
    from app.config import get_settings
    settings = get_settings()
    if not all([settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_from_number]):
        logger.warning("Twilio credentials not configured")
        return None
    return TwilioService(
        account_sid=settings.twilio_account_sid,
        auth_token=settings.twilio_auth_token,
        from_number=settings.twilio_from_number,
    )
