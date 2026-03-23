import io
import logging
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models.audit_log import AuditLog
from app.models.candidate_site import CandidateSite
from app.models.lead import Lead, LeadStatus
from app.models.user import User
from app.schemas.lead import ApproveRequest, LeadListOutFull, LeadOut, LeadPatch
from app.services.storage import get_storage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/leads", tags=["leads"])


def _lead_to_list_out(lead: Lead) -> LeadListOutFull:
    extracted_name = None
    if lead.extracted_json:
        extracted_name = lead.extracted_json.get("name")
    if not extracted_name and lead.edited_json:
        extracted_name = lead.edited_json.get("name")
    return LeadListOutFull(
        id=lead.id,
        created_at=lead.created_at,
        status=lead.status,
        image_url=lead.image_url,
        extracted_name=extracted_name,
        do_not_contact=lead.do_not_contact,
    )


@router.post("", response_model=LeadOut, status_code=201)
def create_lead(
    image: UploadFile = File(...),
    crop_x: Optional[float] = Form(None),
    crop_y: Optional[float] = Form(None),
    crop_width: Optional[float] = Form(None),
    crop_height: Optional[float] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new lead by uploading a business sign photo."""
    from app.workers.ocr_job import ocr_job

    # Read image bytes
    image_bytes = image.file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image file")

    # Server-side crop if coordinates provided
    if all(v is not None for v in [crop_x, crop_y, crop_width, crop_height]):
        try:
            from PIL import Image as PILImage
            img = PILImage.open(io.BytesIO(image_bytes))
            img_w, img_h = img.size
            # Coordinates are relative (0.0-1.0) or absolute pixels
            # If values are <= 1.0, treat as relative
            if crop_x <= 1.0 and crop_y <= 1.0 and crop_width <= 1.0 and crop_height <= 1.0:
                left = int(crop_x * img_w)
                top = int(crop_y * img_h)
                right = int((crop_x + crop_width) * img_w)
                bottom = int((crop_y + crop_height) * img_h)
            else:
                left = int(crop_x)
                top = int(crop_y)
                right = int(crop_x + crop_width)
                bottom = int(crop_y + crop_height)
            cropped = img.crop((left, top, right, bottom))
            buf = io.BytesIO()
            cropped.save(buf, format=img.format or "JPEG")
            image_bytes = buf.getvalue()
            logger.info(f"Cropped image to ({left},{top},{right},{bottom})")
        except Exception as e:
            logger.warning(f"Server-side crop failed: {e}, using original")

    # Upload to storage
    storage = get_storage()
    filename = storage.generate_unique_filename(image.filename or "scan.jpg")
    content_type = image.content_type or "image/jpeg"
    image_url = storage.upload_file_sync(image_bytes, filename, content_type)

    # Create lead
    lead = Lead(
        created_by=current_user.id,
        status=LeadStatus.pending.value,
        image_url=image_url,
    )
    db.add(lead)
    db.commit()
    db.refresh(lead)

    # Enqueue OCR job
    try:
        ocr_job.delay(lead.id)
    except Exception as e:
        logger.error(f"Failed to enqueue OCR job for lead {lead.id}: {e}")
        lead.status = LeadStatus.error.value
        lead.status_detail = "Failed to enqueue OCR job"
        db.commit()

    db.refresh(lead)
    return lead


@router.get("", response_model=List[LeadListOutFull])
def list_leads(
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List leads, optionally filtered by status or search term."""
    query = db.query(Lead).filter(Lead.created_by == current_user.id)

    if status_filter:
        query = query.filter(Lead.status == status_filter)

    leads = query.order_by(Lead.created_at.desc()).offset(skip).limit(limit).all()
    return [_lead_to_list_out(lead) for lead in leads]


@router.get("/{lead_id}", response_model=LeadOut)
def get_lead(
    lead_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a lead by ID."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead


@router.patch("/{lead_id}", response_model=LeadOut)
def patch_lead(
    lead_id: str,
    patch: LeadPatch,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update edited fields of a lead."""
    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    if patch.edited_json is not None:
        lead.edited_json = patch.edited_json.model_dump(exclude_none=False)

    db.commit()
    db.refresh(lead)
    return lead


@router.post("/{lead_id}/approve", response_model=LeadOut)
def approve_lead(
    lead_id: str,
    req: ApproveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Approve or reject a lead."""
    if req.action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="action must be 'approve' or 'reject'")

    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    if req.action == "approve":
        if lead.status not in (
            LeadStatus.enrichment_complete.value,
            LeadStatus.approved.value,
            LeadStatus.rejected.value,
        ):
            raise HTTPException(
                status_code=400,
                detail=f"Cannot approve lead with status {lead.status}",
            )

        if req.chosen_candidate_id:
            candidate = db.query(CandidateSite).filter(
                CandidateSite.id == req.chosen_candidate_id,
                CandidateSite.lead_id == lead_id,
            ).first()
            if not candidate:
                raise HTTPException(status_code=404, detail="Candidate site not found")
            lead.chosen_candidate_id = req.chosen_candidate_id

        lead.status = LeadStatus.approved.value
        action_name = "approved"
    else:
        lead.status = LeadStatus.rejected.value
        action_name = "rejected"

    # Create audit log entry
    audit = AuditLog(
        user_id=current_user.id,
        lead_id=lead_id,
        action=action_name,
        metadata_json={
            "chosen_candidate_id": req.chosen_candidate_id,
            "previous_status": lead.status,
        },
    )
    db.add(audit)
    db.commit()
    db.refresh(lead)
    return lead


@router.post("/{lead_id}/rerun", response_model=LeadOut)
def rerun_lead(
    lead_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Rerun OCR and enrichment for a lead."""
    from app.workers.ocr_job import ocr_job

    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    if not lead.image_url:
        raise HTTPException(status_code=400, detail="Lead has no image to reprocess")

    # Clear previous results
    db.query(CandidateSite).filter(CandidateSite.lead_id == lead_id).delete()
    lead.status = LeadStatus.pending.value
    lead.status_detail = "Re-queued for processing"
    lead.raw_ocr_text = None
    lead.extracted_json = None
    lead.chosen_candidate_id = None
    db.commit()

    try:
        ocr_job.delay(lead.id)
    except Exception as e:
        logger.error(f"Failed to enqueue rerun OCR job: {e}")

    db.refresh(lead)
    return lead
