import json
from typing import Annotated
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT / ".env" if (ROOT / ".env").exists() else ROOT / "app/.env"),
        extra="ignore",
        hide_input_in_errors=True,
    )
    database_url: str
    qdrant_url: str
    qdrant_api_key: str
    groq_api_key: str
    groq_model: str = "openai/gpt-oss-120b"
    groq_fallback_model: str = "openai/gpt-oss-20b"
    direct_reply_initial_ms: int = Field(default=250, ge=0, le=1000)
    direct_reply_chunk_ms: int = Field(default=22, ge=0, le=100)
    gemini_api_key: str
    gemini_model: str = "gemini-3.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    github_username: str = "HamzaAderdour"
    github_token: str = ""
    admin_sync_token: str
    admin_password: str = ""
    admin_session_secret: str = ""
    admin_origin: str = ""
    cors_origins: Annotated[list[str], NoDecode] = [
        "http://localhost:3000", "http://localhost:8080",
        "http://127.0.0.1:3000", "http://127.0.0.1:8080",
    ]
    contact_notify_to: str = ""
    resend_api_key: str = Field(default="", repr=False)
    resend_from_email: str = "Portfolio <onboarding@resend.dev>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_to: str = ""

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value):
        if isinstance(value, str):
            value = value.strip()
            value = json.loads(value) if value.startswith("[") else value.split(",")
        if isinstance(value, list):
            return [item.strip() if isinstance(item, str) else item for item in value if item != ""]
        return value
