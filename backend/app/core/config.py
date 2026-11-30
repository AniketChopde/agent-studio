from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import Set, Optional
import os

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App & Security
    APP_ENV: str = "development"
    JWT_SECRET: str = "supersecretjwtkeyforagentstudiomin32characterslong"
    SECRETS_FERNET_KEY: str = "O1E2x3Y4z5A6B7C8D9E0F1G2H3I4J5K6L7M8N9O0P1Q="
    DATABASE_URL: str = "postgresql+asyncpg://postgres@localhost:5432/agent_studio"
    DATA_DIR: str = "./data"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Single Admin Credentials (MVP)
    ADMIN_EMAIL: str = "admin@agentstudio.local"
    ADMIN_PASSWORD_HASH: str = "$2b$12$ab9r8A1V3CtCrStmkCPepO6tqAmuxe/3uTN6YetY7pV3gRy1F9ouK"

    # Gemini Chat Models (required from env / validated)
    GEMINI_API_KEY: str = ""
    GEMINI_FAST_MODEL: str = "gemini-3.8-flash"
    GEMINI_PRO_MODEL: str = "gemini-3.1-pro-preview"
    DEEPGRAM_API_KEY: str = ""
    SERPAPI_API_KEY: str = ""

    # Decoupled Embedding Settings (System-wide, independent of chat provider)
    EMBED_PROVIDER: str = "gemini"
    EMBED_MODEL: str = "models/gemini-embedding-001"
    EMBED_DIM: Optional[int] = None

    # Fallback Azure Chat Settings (Optional)
    AZURE_OPENAI_API_KEY: str = ""
    AZURE_OPENAI_ENDPOINT: str = ""
    AZURE_OPENAI_API_VERSION: str = "2024-05-01-preview"
    AZURE_CHAT_DEPLOYMENT: str = ""

    # Runtime Sandbox & Guardrails
    SANDBOX_PROVIDER: str = "docker"  # "modal" in production, "docker" for local dev
    RATE_LIMIT_PER_KEY: int = 30      # requests per minute
    WIDGET_DAILY_LIMIT: int = 500     # daily message cap per widget key
    MAX_CONVERSATION_TURNS: int = 20  # trim beyond 20 turns on turn boundaries
    STRICT_MODEL_CHECK: bool = False

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        if not isinstance(v, str):
            return v
        if v.startswith("postgres://"):
            return v.replace("postgres://", "postgresql+asyncpg://", 1)
        if v.startswith("postgresql://") and "+asyncpg" not in v:
            return v.replace("postgresql://", "postgresql+asyncpg://", 1)
        return v

    @field_validator("EMBED_DIM", mode="before")
    @classmethod
    def parse_empty_int(cls, v):
        if v == "" or v is None:
            return None
        return int(v)

    @property
    def checkpoint_dsn(self) -> str:
        # LangGraph AsyncPostgresSaver uses psycopg, so strip '+asyncpg'
        return self.DATABASE_URL.replace("+asyncpg", "")

settings = Settings()
