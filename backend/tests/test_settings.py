import pytest

from app.config import Settings


@pytest.mark.parametrize("setting", [
    '["http://localhost:3000", "http://localhost:8080"]',
    "http://localhost:3000, http://localhost:8080",
    None,
])
def test_cors_environment(monkeypatch, setting):
    origins = ["http://localhost:3000", "http://localhost:8080"]
    if setting is None:
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        origins += ["http://127.0.0.1:3000", "http://127.0.0.1:8080"]
    else:
        monkeypatch.setenv("CORS_ORIGINS", setting)
    settings = Settings(_env_file=None, database_url="test", qdrant_url="test",
                        qdrant_api_key="test", groq_api_key="test", gemini_api_key="test",
                        admin_sync_token="test")
    assert settings.cors_origins == origins
