import logging
from datetime import datetime, timezone

from celery import shared_task
from celery.exceptions import MaxRetriesExceededError

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3, name="app.workers.ocr_job.ocr_job")
def ocr_job(self, lead_id: str):
    """
    OCR pipeline task:
    1. Load lead from DB
    2. Set status = ocr_processing
    3. Download image
    4. Run OCR
    5. Save extracted data
    6. Set status = ocr_complete
    7. Trigger enrichment_job
    """
    from app.database import get_db_context
    from app.models.lead import Lead, LeadStatus
    from app.services.ocr import get_ocr_service
    from app.services.storage import get_storage
    from app.workers.enrichment_job import enrichment_job

    logger.info(f"Starting OCR job for lead {lead_id}")

    try:
        with get_db_context() as db:
            lead = db.query(Lead).filter(Lead.id == lead_id).first()
            if not lead:
                logger.error(f"Lead {lead_id} not found")
                return

            # Update status
            lead.status = LeadStatus.ocr_processing.value
            lead.status_detail = "Running OCR..."
            db.commit()

        # Download image
        storage = get_storage()
        image_bytes = None

        with get_db_context() as db:
            lead = db.query(Lead).filter(Lead.id == lead_id).first()
            if lead and lead.image_url:
                image_bytes = storage.get_file_bytes(lead.image_url)

        if not image_bytes:
            raise ValueError(f"Could not download image for lead {lead_id}")

        # Run OCR
        ocr_service = get_ocr_service()
        result = ocr_service.extract_text(image_bytes)

        # Save results
        with get_db_context() as db:
            lead = db.query(Lead).filter(Lead.id == lead_id).first()
            if not lead:
                return
            lead.raw_ocr_text = result.raw_text
            lead.extracted_json = result.to_dict()
            lead.status = LeadStatus.ocr_complete.value
            lead.status_detail = f"Extracted {len(result.phones)} phones, {len(result.urls)} URLs"
            db.commit()

        logger.info(f"OCR complete for lead {lead_id}")

        # Trigger enrichment
        enrichment_job.delay(lead_id)

    except Exception as exc:
        logger.error(f"OCR job failed for lead {lead_id}: {exc}", exc_info=True)
        countdown = 2 ** self.request.retries * 10
        try:
            self.retry(exc=exc, countdown=countdown)
        except MaxRetriesExceededError:
            from app.database import get_db_context
            from app.models.lead import Lead, LeadStatus
            with get_db_context() as db:
                lead = db.query(Lead).filter(Lead.id == lead_id).first()
                if lead:
                    lead.status = LeadStatus.error.value
                    lead.status_detail = f"OCR failed after retries: {str(exc)}"
                    db.commit()
