from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql+asyncpg://slo:slo_dev_password@localhost:5432/slo_advisor"
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    api_key: str = "demo-api-key-123"
    azure_openai_chat_deployment: str = "gpt-4o"
    azure_openai_chat_api_version: str = "2025-01-01-preview"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_embedding_api_version: str = "2023-05-15"
    embedding_dimensions: int = 1536

    # Tier-based floor/ceiling rules (from design spec)
    tier_bounds: dict = {
        "CRITICAL": {
            "availability": {"min": 99.9, "max": 99.99},
            "p95_latency": {"min": 50, "max": 500},
            "error_rate": {"min": 0.01, "max": 0.1},
        },
        "IMPORTANT": {
            "availability": {"min": 99.5, "max": 99.95},
            "p95_latency": {"min": 100, "max": 1000},
            "error_rate": {"min": 0.05, "max": 0.5},
        },
        "STANDARD": {
            "availability": {"min": 99.0, "max": 99.9},
            "p95_latency": {"min": 200, "max": 2000},
            "error_rate": {"min": 0.1, "max": 1.0},
        },
    }

    # Stage 2 tuning parameters
    headroom_buffer_availability: float = 0.05  # percentage points
    headroom_factor_latency: float = 1.15  # multiplier
    error_budget_target_min: float = 0.50
    error_budget_target_max: float = 0.70

    # RAG parameters
    similarity_threshold: float = 0.7
    rag_token_budget: int = 2000

    # Rate limiting
    rate_limit_reads: str = "100/minute"
    rate_limit_writes: str = "10/minute"

    model_config = {"env_file": ".env"}


settings = Settings()
