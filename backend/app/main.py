import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from alembic.config import Config
from alembic import command
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from app.models.invoice import (
    Invoice,
    InvoiceLineItem,
    InvoiceTax,
    InvoiceValidationIssue,
    InvoiceCorrectionHistory,
)
from app.services.demo_data import seed_demo_invoices
from app.api.auth import router as auth_router
from app.api.invoices import router as invoices_router
from app.api.analytics import router as analytics_router
from app.api.reports import router as reports_router

logger = logging.getLogger("hisab.api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")

if not settings.is_production and not settings.is_cloudinary_configured:
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

def run_db_migrations():
    """Runs Alembic database migrations. Fails application startup if migrations fail."""
    alembic_ini_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "alembic.ini")
    if not os.path.exists(alembic_ini_path):
        logger.error(f"FATAL: alembic.ini not found at {alembic_ini_path}")
        raise RuntimeError(f"Alembic configuration missing at {alembic_ini_path}")
    try:
        cfg = Config(alembic_ini_path)
        if not cfg.get_main_option("sqlalchemy.url"):
            cfg.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
        logger.info("Executing database migrations with Alembic...")
        command.upgrade(cfg, "head")
        logger.info("Database migrations applied successfully.")
    except Exception as e:
        logger.error(f"FATAL: Database migration failed: {e}", exc_info=True)
        raise RuntimeError(f"Database migration failed: {e}") from e

def init_demo_user():
    """Initializes the isolated interactive demo user with sample data."""
    db = SessionLocal()
    try:
        demo_user = db.query(User).filter(User.email == "demo@hisab.app").first()
        if not demo_user:
            demo_user = User(
                email="demo@hisab.app",
                hashed_password=get_password_hash("demo12345"),
                full_name="Demo Business Owner",
                business_name="Hisab Enterprise Store",
            )
            db.add(demo_user)
            db.commit()
            db.refresh(demo_user)
        seed_demo_invoices(db, demo_user.id)
    except Exception as e:
        logger.warning(f"Demo user initialization notice: {e}")
    finally:
        db.close()

# Run migrations at startup
run_db_migrations()
init_demo_user()

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield

app = FastAPI(
    title=settings.PROJECT_NAME,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# Global exception handler ensures 500 errors pass through CORSMiddleware
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled server error on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred. Please try again shortly."},
    )

# Configure CORS with explicit allowed origins, methods, and headers
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    # Vite hops to the next free port (5174, 5175, ...) when 5173 is taken; allow any local dev port
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Mount Routers
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(invoices_router, prefix=settings.API_V1_STR)
app.include_router(analytics_router, prefix=settings.API_V1_STR)
app.include_router(reports_router, prefix=settings.API_V1_STR)

# Backward-compatibility redirect for requests missing the /api prefix
@app.api_route("/auth/{path:path}", methods=["GET", "POST", "PUT", "DELETE"], include_in_schema=False)
async def redirect_auth_routes(path: str):
    """Gracefully redirects requests missing the /api prefix to the canonical /api/auth endpoint."""
    return RedirectResponse(
        url=f"{settings.API_V1_STR}/auth/{path}",
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )

@app.get("/")
def root():
    return {
        "app": "HISAB — Intelligent Invoice Extraction & Verification System",
        "tagline": "Paper in. Hisab sorted.",
        "status": "online",
        "version": "1.0.0",
    }
