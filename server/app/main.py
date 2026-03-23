import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
import os

from app.auth.router import router as auth_router
from app.config import get_settings
from app.routers.leads import router as leads_router
from app.routers.messages import router as messages_router
from app.routers.webhooks import router as webhooks_router

settings = get_settings()

logging.basicConfig(
    level=logging.INFO if settings.env != "production" else logging.WARNING,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown events."""
    # Ensure S3 bucket exists on startup
    try:
        from app.services.storage import get_storage
        storage = get_storage()
        storage._ensure_bucket()
        logger.info("Storage initialized")
    except Exception as e:
        logger.warning(f"Storage init warning: {e}")

    # Ensure uploads directory exists for local storage
    os.makedirs("uploads", exist_ok=True)

    yield
    logger.info("Shutting down")


app = FastAPI(
    title="SBM Scanning Tool API",
    description="Lead capture, enrichment, and outreach tool for marketing agencies",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS — allow all origins in dev; restrict in production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if not settings.is_production else ["https://sbmagency.com"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(auth_router)
app.include_router(leads_router)
app.include_router(messages_router)
app.include_router(webhooks_router)


# Serve local uploads
if os.path.exists("uploads"):
    app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


@app.get("/health", tags=["system"])
def health_check():
    return {"status": "ok", "service": "sbm-scanning-tool"}


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )
