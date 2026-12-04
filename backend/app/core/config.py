"""Runtime configuration, loaded from environment variables (12-factor).

Nothing secret has a default value. Every secret is optional so the service can
boot locally with zero configuration (SQLite + open API), while production sets
them through the hosting provider's secret store.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "CareIntake AI"
    app_version: str = "1.0.0"
    environment: str = "development"

    # Persistence. Railway/Heroku style `postgres://` URLs are normalised in db.py.
    database_url: str = "sqlite:///./careintake.db"

    # Security
    api_key: str | None = None  # when set, required as `X-API-Key` on data endpoints
    vapi_webhook_secret: str | None = None  # when set, required as `X-Vapi-Secret` on the webhook
    cors_origins: str = "*"  # comma separated

    # Observability. The assessment asks us to log the final collected payload;
    # this is safe only because the demo uses fictional data. Turn off for real PHI.
    log_full_payloads: bool = True

    # Demo behaviour
    seed_demo_data: bool = True
    clinic_timezone: str = "America/New_York"

    # Public, non-secret values surfaced to the dashboard
    public_phone_number: str | None = None
    vapi_public_key: str | None = None
    vapi_assistant_id: str | None = None
    voice_stack: str = "Vapi · Deepgram Nova-3 · GPT-4.1 · ElevenLabs Flash v2.5"

    # Optional: Groq-powered post-call summaries (free tier is plenty for this volume)
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
