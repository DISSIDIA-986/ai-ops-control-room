from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # LLM
    LLM_PROVIDER: str = "ollama"
    LLM_BASE_URL: str = "http://localhost:11434/v1"
    LLM_API_KEY: str = "ollama"
    LLM_MODEL: str = "qwen3.5:4b"

    # Auth
    SECRET_KEY: str = "change-me-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Database
    DATABASE_URL: str = "sqlite:///app.db"

    # Evaluation
    EVAL_DRIFT_THRESHOLD: float = 0.7
    LLM_TIMEOUT_SECONDS: int = 180  # Reasoning models (e.g. Qwen3.5) need longer

    # Background jobs
    TELEMETRY_INTERVAL_SECONDS: int = 60
    EVAL_INTERVAL_HOURS: int = 4

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
