import os
import json
from typing import List, Union, Any
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_CORS_ORIGINS = [
    "https://hisaab-mu-seven.vercel.app",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

DEFAULT_SQLITE_URL = f"sqlite:///{os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), 'hisab.db')}"

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        case_sensitive=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "Hisaab — Intelligent Invoice Assistant"
    API_V1_STR: str = "/api"
    SECRET_KEY: str = "hisab_super_secure_jwt_secret_key_change_in_production_2024"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # Database: Default to SQLite for local zero-config testing, or PostgreSQL on Render
    DATABASE_URL: str = DEFAULT_SQLITE_URL

    # File uploads storage (local fallback for dev/tests)
    UPLOAD_DIR: str = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "uploads"
    )

    # Cloudinary persistent storage (required in production)
    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""
    ENVIRONMENT: str = "development"

    @property
    def is_cloudinary_configured(self) -> bool:
        return bool(
            self.CLOUDINARY_CLOUD_NAME.strip()
            and self.CLOUDINARY_API_KEY.strip()
            and self.CLOUDINARY_API_SECRET.strip()
        )

    @property
    def is_production(self) -> bool:
        return bool(
            os.getenv("RENDER")
            or os.getenv("RENDER_SERVICE_ID")
            or self.ENVIRONMENT.strip().lower() in {"production", "prod"}
        )

    # CORS origins: annotated as Union[List[str], str] so EnvSettingsSource accepts strings without failing json.loads
    BACKEND_CORS_ORIGINS: Union[List[str], str] = DEFAULT_CORS_ORIGINS

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Any) -> List[str]:
        if v is None or v == "":
            return DEFAULT_CORS_ORIGINS

        # If already a list/tuple/set
        if isinstance(v, (list, tuple, set)):
            clean = [str(item).strip().strip("'\"").rstrip("/") for item in v if str(item).strip()]
            return clean if clean else DEFAULT_CORS_ORIGINS

        # If a string from environment variable
        if isinstance(v, str):
            v_trimmed = v.strip()
            if not v_trimmed:
                return DEFAULT_CORS_ORIGINS

            # Attempt JSON array parsing if it starts/ends with brackets
            if v_trimmed.startswith("[") and v_trimmed.endswith("]"):
                try:
                    parsed = json.loads(v_trimmed)
                    if isinstance(parsed, list):
                        clean = [str(item).strip().strip("'\"").rstrip("/") for item in parsed if str(item).strip()]
                        return clean if clean else DEFAULT_CORS_ORIGINS
                except Exception:
                    # Strip outer brackets and quotes if malformed JSON or Python-style list: ['...']
                    v_trimmed = v_trimmed.strip("[]").replace("'", "").replace('"', "")

            # Split comma-separated string and normalize trailing slashes
            items = [item.strip().strip("'\"").rstrip("/") for item in v_trimmed.split(",") if item.strip().strip("'\"")]
            return items if items else DEFAULT_CORS_ORIGINS

        return DEFAULT_CORS_ORIGINS

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: Any) -> str:
        if isinstance(v, str):
            raw = v.strip()
            # Normalize legacy postgres:// and postgresql:// to use psycopg (Psycopg 3)
            if raw.startswith("postgres://"):
                return raw.replace("postgres://", "postgresql+psycopg://", 1)
            if raw.startswith("postgresql://") and not raw.startswith("postgresql+"):
                return raw.replace("postgresql://", "postgresql+psycopg://", 1)
            return raw if raw else DEFAULT_SQLITE_URL
        return str(v) if v else DEFAULT_SQLITE_URL

settings = Settings()
