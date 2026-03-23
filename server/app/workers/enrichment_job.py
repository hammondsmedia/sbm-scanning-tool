import logging

from celery.exceptions import MaxRetriesExceededError

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, max_retries=3, name="app.workers.enrichment_job.enrichment_job")
def enrichment_job(self, lead_id: str):
    """
    Enrichment pipeline task:
    1. Load lead from DB
    2. Set status = enriching
    3. Run EnrichmentService
    4. Persist top 3 CandidateSite rows
    5. Set status = enrichment_complete
    """
    from app.database import get_db_context
    from app.models.lead import Lead, LeadStatus
    from app.models.candidate_site import CandidateSite
    from app.services.enrichment import get_enrichment_service, OCRResult
    from app.services.ocr import OCRResult as OCRResultClass

    logger.info(f"Starting enrichment job for lead {lead_id}")

    try:
        # Load extracted data
        extracted_json = None
        with get_db_context() as db:
            lead = db.query(Lead).filter(Lead.id == lead_id).first()
            if not lead:
                logger.error(f"Lead {lead_id} not found")
                return

            extracted_json = lead.extracted_json
            lead.status = LeadStatus.enriching.value
            lead.status_detail = "Finding candidate sites..."
            db.commit()

        if not extracted_json:
            logger.warning(f"No extracted_json for lead {lead_id}, skipping enrichment")
            with get_db_context() as db:
                lead = db.query(Lead).filter(Lead.id == lead_id).first()
                if lead:
                    lead.status = LeadStatus.enrichment_complete.value
                    lead.status_detail = "No text extracted to enrich"
                    db.commit()
            return

        # Build OCRResult from stored JSON
        extracted = OCRResultClass(
            raw_text=extracted_json.get("raw_text", ""),
            business_name=extracted_json.get("name"),
            phones=extracted_json.get("phones", []),
            urls=extracted_json.get("urls", []),
            emails=extracted_json.get("emails", []),
            address=extracted_json.get("address"),
            socials=extracted_json.get("socials", {}),
        )

        # Run enrichment
        enrichment_service = get_enrichment_service()
        candidates = enrichment_service.enrich(extracted, timeout_seconds=55)

        # Save results
        with get_db_context() as db:
            lead = db.query(Lead).filter(Lead.id == lead_id).first()
            if not lead:
                return

            # Clear existing candidates
            db.query(CandidateSite).filter(CandidateSite.lead_id == lead_id).delete()

            # Save top 3
            for candidate in candidates:
                evidence = candidate.evidence
                site = CandidateSite(
                    lead_id=lead_id,
                    url=candidate.url,
                    source_type=candidate.source_type,
                    score=candidate.score,
                    confidence=candidate.confidence,
                    evidence_json=evidence.to_evidence_json() if evidence else {},
                    extracted_site_json=evidence.to_extracted_site_json() if evidence else {},
                )
                db.add(site)

            lead.status = LeadStatus.enrichment_complete.value
            lead.status_detail = f"Found {len(candidates)} candidate site(s)"
            db.commit()

        logger.info(f"Enrichment complete for lead {lead_id}: {len(candidates)} candidates")

    except Exception as exc:
        logger.error(f"Enrichment job failed for lead {lead_id}: {exc}", exc_info=True)
        countdown = 2 ** self.request.retries * 30
        try:
            self.retry(exc=exc, countdown=countdown)
        except MaxRetriesExceededError:
            from app.database import get_db_context
            from app.models.lead import Lead, LeadStatus
            with get_db_context() as db:
                lead = db.query(Lead).filter(Lead.id == lead_id).first()
                if lead:
                    lead.status = LeadStatus.error.value
                    lead.status_detail = f"Enrichment failed after retries: {str(exc)}"
                    db.commit()
