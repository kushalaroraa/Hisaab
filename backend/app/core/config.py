import os
import json
from typing import List, Union
from pydantic_settings import BaseSettings

def get_normalized_database_url() -> str:
    default_sqlite = f"sqlite:///{os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), 'hisab.db')}"
    raw_url = os.getenv("DATABASE_URL", default_sqlite)
    # Render and Heroku often provide postgres:// which SQLAlchemy 2.0 rejects
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql://", 1)
    return raw_url

def parse_cors_origins() -> List[str]:
    raw = os.getenv("BACKEND_CORS_ORIGINS")
    default_origins = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "*",
    ]
    if not raw:
        return default_origins
    
    # Try parsing as JSON array
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return parsed
    except Exception:
        pass

    # Comma-separated list fallback
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins if origins else default_origins

class Settings(BaseSettings):
    PROJECT_NAME: str = "Hisaab — Intelligent Invoice Assistant"
    API_V1_STR: str = "/api"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "hisab_super_secure_jwt_secret_key_change_in_production_2024")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # Database: Default to SQLite for local zero-config testing, or PostgreSQL on Render
    DATABASE_URL: str = get_normalized_database_url()

    # File uploads storage
    UPLOAD_DIR: str = os.getenv(
        "UPLOAD_DIR",
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "uploads")
    )

    # CORS origins
    BACKEND_CORS_ORIGINS: List[str] = parse_cors_origins()

    class Config:
        case_sensitive = True

settings = Settings()
