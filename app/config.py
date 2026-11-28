from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration comes from environment variables (12-factor style)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://ipoflow:ipoflow@localhost:5432/ipoflow"

    # Auth / secrets. Real environments must override these (Secrets Manager on AWS).
    jwt_secret: str = "change-me-in-real-environments"
    jwt_expire_minutes: int = 60
    admin_api_key: str = "dev-admin-key"
    provider_webhook_secret: str = "dev-provider-secret"
    password_hash_iterations: int = 200_000

    # Queue: "memory" (tests / single process) or "sqs" (ElasticMQ locally, SQS on AWS)
    queue_backend: str = "memory"
    sqs_queue_name: str = "ipoflow-events"
    sqs_dlq_name: str = "ipoflow-events-dlq"
    sqs_queue_url: str | None = None  # set this on AWS (Terraform output) to skip create_queue
    sqs_endpoint_url: str | None = None  # set for ElasticMQ / LocalStack / Floci
    sqs_max_receives: int = 5
    aws_region: str = "ap-south-1"

    # Mandate lifecycle
    mandate_ttl_seconds: int = 900

    # Simulated payment provider
    provider_auto_callback: bool = False
    provider_callback_url: str = "http://api:8000/provider/callback"
    provider_callback_delay_seconds: float = 2.0
    provider_failure_rate: float = 0.10
    provider_expire_rate: float = 0.05
    provider_duplicate_callback_rate: float = 0.10


@lru_cache
def get_settings() -> Settings:
    return Settings()
