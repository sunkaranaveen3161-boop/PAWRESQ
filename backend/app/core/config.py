from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables / the .env file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    APP_NAME: str = "PAWRESQ API"
    ENVIRONMENT: str = "development"

    DATABASE_URL: str = "mysql+pymysql://pawresq:pawresq@localhost:3306/pawresq?charset=utf8mb4"

    JWT_SECRET_KEY: str = Field(..., min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(30, gt=0)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(7, gt=0)

    # Comma-separated string in .env, exposed as a list.
    CORS_ORIGINS: str = ""

    # Base URL clients use to reach this API. Used to build local-storage upload/download links.
    # For a phone on the same Wi-Fi, use the PC's LAN IP, e.g. http://192.168.1.10:8000
    PUBLIC_BASE_URL: str = "http://127.0.0.1:8000"

    # --- File storage ---
    STORAGE_BACKEND: Literal["local", "s3"] = "local"
    LOCAL_UPLOAD_DIR: str = "local_uploads"
    PRESIGN_EXPIRE_SECONDS: int = Field(300, ge=30, le=3600)
    MAX_IMAGE_MB: int = Field(10, ge=1, le=50)
    MAX_DOCUMENT_MB: int = Field(15, ge=1, le=50)
    MAX_PENDING_UPLOADS_PER_USER: int = Field(20, ge=1)
    PENDING_UPLOAD_TTL_HOURS: int = Field(24, ge=1)

    S3_BUCKET: str | None = None
    AWS_REGION: str = "ap-south-1"
    AWS_ACCESS_KEY_ID: str | None = None
    AWS_SECRET_ACCESS_KEY: str | None = None
    # Optional: only for S3-compatible services or tests (leave empty for real AWS).
    S3_ENDPOINT_URL: str | None = None

    # --- Emergency reports ---
    MAX_IMAGES_PER_REPORT: int = Field(5, ge=1, le=10)
    # A user can't have more than this many open (not CLOSED) reports at once: limits spam.
    MAX_OPEN_REPORTS_PER_USER: int = Field(5, ge=1)

    # --- Reaching rescuers (no automatic assignment; see docs/BACKEND_PLAN.md) ---
    NOTIFY_RADIUS_KM: float = Field(5, gt=0, le=100)
    NOTIFY_MAX_RESCUERS: int = Field(5, ge=1, le=50)
    MAX_NOTIFY_RADIUS_KM: float = Field(50, gt=0, le=500)  # upper limit for admin re-notify
    LOCATION_STALE_MINUTES: int = Field(60, ge=1)  # older rescuer locations are not used
    RESPONSE_WINDOW_SECONDS: int = Field(120, ge=10)  # then the case goes to UNDER_REVIEW

    # --- Lost & Found image matching (CLIP + ChromaDB) ---
    MAX_IMAGES_PER_LOST_FOUND: int = Field(5, ge=1, le=10)
    MAX_ACTIVE_LOST_FOUND_PER_USER: int = Field(10, ge=1)
    IMAGE_MATCHING_ENABLED: bool = True
    # Image matching starts with dogs and cats (spec Module 4); other animals can still be reported.
    MATCH_ANIMAL_TYPES: str = "DOG,CAT"
    CLIP_MODEL_NAME: str = "openai/clip-vit-base-patch32"
    CHROMA_PATH: str = "chroma_data"
    MATCH_MAX_DISTANCE_KM: float = Field(25, gt=0)       # candidates further apart are ignored
    MATCH_MAX_DAYS_APART: int = Field(60, ge=1)          # ...and so are reports months apart
    MATCH_MIN_IMAGE_SCORE: float = Field(0.80, ge=0, le=1)  # cosine similarity of CLIP vectors
    MATCH_MIN_FINAL_SCORE: float = Field(0.65, ge=0, le=1)
    MATCH_MAX_RESULTS: int = Field(5, ge=1, le=20)        # matches kept per report

    @property
    def match_animal_types(self) -> set[str]:
        return {t.strip().upper() for t in self.MATCH_ANIMAL_TYPES.split(",") if t.strip()}

    # --- Animal profiles, health records and reminders ---
    MAX_ANIMALS_PER_USER: int = Field(20, ge=1)
    MAX_FILES_PER_ANIMAL: int = Field(50, ge=1)
    # Reminders are sent at this local hour on (due date - remind_days_before). The app's users
    # are in one time zone (India, UTC+5:30), so a fixed offset is enough.
    REMINDER_HOUR_LOCAL: int = Field(9, ge=0, le=23)
    APP_UTC_OFFSET_MINUTES: int = Field(330, ge=-720, le=840)
    REMINDER_DEFAULT_DAYS_BEFORE: int = Field(1, ge=0, le=30)

    # --- Animal-care assistant (RAG: MiniLM + ChromaDB + Groq) ---
    ASSISTANT_ENABLED: bool = True
    # llama-3.3-70b-versatile was shut down for free/dev keys on 2026-08-16; Groq recommends gpt-oss-120b.
    GROQ_CHAT_MODEL: str = "openai/gpt-oss-120b"
    # Sent as reasoning_effort for reasoning models (gpt-oss: low/medium/high; qwen3.8: none..high).
    # Empty = not sent (for models without reasoning). "low" keeps answers fast and within the token limit.
    GROQ_CHAT_REASONING_EFFORT: str | None = "low"
    TEXT_EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    KNOWLEDGE_BASE_PATH: str | None = None  # default: the knowledge_base/ folder next to backend/
    RAG_TOP_K: int = Field(4, ge=1, le=10)
    RAG_MIN_SIMILARITY: float = Field(0.30, ge=0, le=1)  # weaker passages are not used
    ASSISTANT_MAX_QUESTIONS_PER_HOUR: int = Field(30, ge=1)  # per user (Groq free tier limits)

    # --- Login protection ---
    LOGIN_MAX_FAILED_ATTEMPTS: int = Field(10, ge=3)  # per email + IP address
    LOGIN_LOCKOUT_MINUTES: int = Field(15, ge=1)

    # --- Background scheduler (runs inside the API process; run ONE worker) ---
    SCHEDULER_ENABLED: bool = True
    SCHEDULER_INTERVAL_SECONDS: int = Field(30, ge=5)

    # --- AI photo description (Groq, trial feature; see docs/SCOPE_CHANGES.md Change 1) ---
    AI_DESCRIPTION_ENABLED: bool = True
    GROQ_API_KEY: str | None = None
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    GROQ_VISION_MODEL: str = "qwen/qwen3.8-27b"
    GROQ_TIMEOUT_SECONDS: float = Field(30, gt=0, le=120)
    # Groq accepts base64 images up to about 4 MB of request; raw bytes above this are not sent
    # inline (with S3 storage a presigned URL is sent instead, which allows larger files).
    GROQ_MAX_INLINE_IMAGE_BYTES: int = Field(3 * 1024 * 1024, ge=100_000)
    # Free tier allows ~3 photos a minute (7000 input tokens/min). Photo descriptions run in the
    # background, so on HTTP 429 they wait as long as Groq asks (capped) and try again.
    GROQ_VISION_RATE_LIMIT_RETRIES: int = Field(2, ge=0, le=5)
    GROQ_RATE_LIMIT_MAX_WAIT_SECONDS: float = Field(30, ge=0, le=120)

    @property
    def ai_description_active(self) -> bool:
        return self.AI_DESCRIPTION_ENABLED and bool(self.GROQ_API_KEY)

    @model_validator(mode="after")
    def _check_s3_settings(self) -> "Settings":
        if self.STORAGE_BACKEND == "s3" and not self.S3_BUCKET:
            raise ValueError("STORAGE_BACKEND=s3 requires S3_BUCKET")
        return self

    @field_validator("JWT_SECRET_KEY")
    @classmethod
    def _reject_placeholder_secret(cls, v: str) -> str:
        if v.startswith("replace-with"):
            raise ValueError("JWT_SECRET_KEY still has the placeholder value from .env.example")
        return v

    @field_validator("DATABASE_URL")
    @classmethod
    def _reject_placeholder_db_password(cls, v: str) -> str:
        if ":change-me@" in v:
            raise ValueError(
                "DATABASE_URL still has the placeholder password 'change-me' from .env.example; "
                "put the password you used in CREATE USER"
            )
        return v

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
