from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    app_name: str = "DClaw App"
    app_env: str = "dev"
    debug: bool = True

    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/dclaw_app"

    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 60
    jwt_algorithm: str = "HS256"

    # ── Login brute-force protection ──────────────────────────────────
    # Per-client failed-login budget within a sliding window; once exceeded,
    # further login attempts are throttled (429) until failures age out.
    login_rate_limit_attempts: int = 5
    login_rate_limit_window_seconds: int = 300

    # Demo user (created by /demo/seed; surfaced in seed response so the
    # landing-page demo flow can auto-log-in).
    demo_user_email: str = "demo@dclawstack.io"
    demo_user_password: str = "DemoPass123!"
    demo_user_name: str = "Demo Operator"
    demo_user_role: str = "manager"

    # ── Demo mode (landing page seed / reset endpoints) ───────────────
    enable_demo_mode: bool = False

    # ── AI Copilot ────────────────────────────────────────────────────
    openrouter_api_key: str | None = None
    openrouter_model: str = "moonshotai/kimi-k2"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    llm_timeout_seconds: float = 30.0

    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
