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
    LLM_TIMEOUT_MIN: int = 60
    LLM_TIMEOUT_MAX: int = 300
    EVAL_MAX_ERROR_RATE: float = 0.5  # Runs with >50% errors are marked failed
    EVAL_RETRY_COOLDOWN: int = 15  # Seconds to wait before retrying a failed question
    EVAL_SCORING_METHOD: str = "semantic"  # "semantic" (requires DEEPSEEK_API_KEY) or "word_overlap"
    LLM_DISABLE_THINKING: bool = True  # Send think:false in Ollama API (Qwen-specific)
    DEEPSEEK_API_KEY: str = ""
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com/v1"
    DEEPSEEK_MODEL: str = "deepseek-chat"
    # Aliases: .env uses DEEPEVAL_JUDGE_* naming
    DEEPEVAL_JUDGE_API_KEY: str = ""
    DEEPEVAL_JUDGE_BASE_URL: str = ""
    DEEPEVAL_JUDGE_MODEL: str = ""

    # Background jobs
    TELEMETRY_INTERVAL_SECONDS: int = 60
    EVAL_INTERVAL_HOURS: int = 4

    # Langfuse Observability — optional, auto-disables if keys missing
    LANGFUSE_PUBLIC_KEY: str = ""
    LANGFUSE_SECRET_KEY: str = ""
    LANGFUSE_HOST: str = "https://us.cloud.langfuse.com"
    LANGFUSE_ENABLED: bool = True

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def langfuse_active(self) -> bool:
        """Langfuse is active only when enabled AND keys are set."""
        return bool(
            self.LANGFUSE_ENABLED
            and self.LANGFUSE_PUBLIC_KEY
            and self.LANGFUSE_SECRET_KEY
        )

    @property
    def deepseek_api_key(self) -> str:
        """Resolve DeepSeek API key from either naming convention."""
        return self.DEEPSEEK_API_KEY or self.DEEPEVAL_JUDGE_API_KEY

    @property
    def deepseek_base_url(self) -> str:
        """Resolve DeepSeek base URL from either naming convention."""
        return self.DEEPSEEK_BASE_URL or self.DEEPEVAL_JUDGE_BASE_URL or "https://api.deepseek.com/v1"

    @property
    def deepseek_model(self) -> str:
        """Resolve DeepSeek model from either naming convention."""
        return self.DEEPSEEK_MODEL or self.DEEPEVAL_JUDGE_MODEL or "deepseek-chat"


settings = Settings()
