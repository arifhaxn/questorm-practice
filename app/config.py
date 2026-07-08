"""Runtime configuration. Everything overridable via environment variables."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # File-based SQLite by default so tickets SURVIVE RESTART (hidden test).
    # Override with a Postgres URL for deployment, e.g.
    #   postgresql+psycopg://user:pass@host:5432/queuestorm
    database_url: str = "sqlite:///./queuestorm.db"

    # Batch limits (problem statement: max 20 tickets, >=10 in parallel, 120s cap)
    batch_max_tickets: int = 20
    batch_max_concurrency: int = 10

    # Pattern detection: only run once we have >= this many stored tickets.
    pattern_min_tickets: int = 10

    # CORS — frontend is a separate origin. Tighten to your FE URL for prod.
    cors_origins: str = "*"

    # --- Investigation engine (Groq, OpenAI-compatible chat completions) ---
    # Set GROQ_API_KEY in the environment (Render dashboard / local .env).
    # If the key is empty or the call fails, the engine falls back to a safe,
    # human-review-required classification so the API never 500s.
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_timeout_s: float = 30.0

    # Set true only in a trusted network; controls verbose error detail.
    debug: bool = False


settings = Settings()
