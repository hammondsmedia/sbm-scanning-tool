from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "sbm_worker",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.workers.ocr_job", "app.workers.enrichment_job"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    result_expires=3600,
    task_soft_time_limit=60,
    task_time_limit=90,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
)
