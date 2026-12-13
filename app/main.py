
import logging

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.core.config import settings
from app.core.limiter import limiter
from app.db.session import get_db

from app.api.auth import router as auth_router
from app.api.profiles import router as profiles_router
from app.api.medical_profiles import router as medical_profiles_router
from app.api.examinations import router as examinations_router
from app.api.vaccinations import router as vaccinations_router
from app.api.reminders import router as reminders_router
from app.api.health_metrics import router as health_metrics_router
from app.api.bmi import router as bmi_router
from app.api.medical_documents import router as medical_documents_router
from app.api.profile_invitations import router as profile_invitations_router
from app.api.age_recommendations import router as age_recommendations_router
from app.api.examination_catalog import router as examination_catalog_router
from app.api.vaccination_recommendations import (
    router as vaccination_recommendations_router,
)
from app.api.epidemic_risk import router as epidemic_risk_router


logger = logging.getLogger(__name__)


# ==========================================
# FASTAPI APPLICATION
# ==========================================

is_production = settings.environment == "production"

app = FastAPI(
    title=settings.app_name,
    description=settings.app_description,
    version=settings.app_version,
    docs_url=None if is_production else "/docs",
    redoc_url=None if is_production else "/redoc",
    openapi_url=None if is_production else "/openapi.json",
)


# ==========================================
# SLOWAPI — RATE LIMITING
# ==========================================

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler,
)

app.add_middleware(SlowAPIMiddleware)


# ==========================================
# CORS
# ==========================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
    ],
    expose_headers=[
        "Content-Disposition",
    ],
    max_age=600,
)


# ==========================================
# API ROUTERS
# ==========================================

app.include_router(auth_router, prefix="/api/v1")
app.include_router(profiles_router, prefix="/api/v1")
app.include_router(medical_profiles_router, prefix="/api/v1")
app.include_router(examinations_router, prefix="/api/v1")
app.include_router(vaccinations_router, prefix="/api/v1")
app.include_router(reminders_router, prefix="/api/v1")
app.include_router(health_metrics_router, prefix="/api/v1")
app.include_router(bmi_router, prefix="/api/v1")
app.include_router(medical_documents_router, prefix="/api/v1")
app.include_router(profile_invitations_router, prefix="/api/v1")
app.include_router(age_recommendations_router, prefix="/api/v1")
app.include_router(examination_catalog_router, prefix="/api/v1")
app.include_router(vaccination_recommendations_router, prefix="/api/v1")
app.include_router(epidemic_risk_router, prefix="/api/v1")


# ==========================================
# SYSTEM ENDPOINTS
# ==========================================

@app.get("/")
def root():
    return {
        "message": "Health Check API работает!",
        "status": "success",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": settings.app_name,
    }


@app.get("/health/db")
def database_health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception:
        logger.exception("Database health check failed")

        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "disconnected",
            },
        )
