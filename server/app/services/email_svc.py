import logging
from typing import Optional

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self, api_key: str, from_email: str = "noreply@sbmagency.com"):
        self.api_key = api_key
        self.from_email = from_email

    def send_email(self, to: str, subject: str, body: str, from_email: Optional[str] = None) -> dict:
        """Send email via SendGrid. Returns {message_id, status}."""
        try:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import Mail

            message = Mail(
                from_email=from_email or self.from_email,
                to_emails=to,
                subject=subject,
                plain_text_content=body,
            )
            sg = SendGridAPIClient(self.api_key)
            response = sg.send(message)
            return {
                "message_id": response.headers.get("X-Message-Id", ""),
                "status": str(response.status_code),
            }
        except ImportError:
            logger.error("sendgrid not installed")
            raise RuntimeError("Email service not available: sendgrid not installed")
        except Exception as e:
            logger.error(f"SendGrid send error to {to}: {e}")
            raise RuntimeError(f"Email send failed: {str(e)}")


def get_email_service() -> Optional[EmailService]:
    from app.config import get_settings
    settings = get_settings()
    if not settings.is_email_enabled:
        return None
    return EmailService(api_key=settings.sendgrid_api_key)
