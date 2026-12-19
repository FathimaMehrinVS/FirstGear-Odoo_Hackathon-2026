from pathlib import Path

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BACKEND.parent / ".env", BACKEND / ".env"),
        extra="ignore", hide_input_in_errors=True,
    )
    app_env: str = "local"
    database_url: str = Field(repr=False)
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=480, gt=0)
    cors_origins: str = "http://localhost:5173"
    timezone: str = "Asia/Kolkata"
    gst_rate: int = 18
    ai_enabled: bool = False
    groq_api_key: SecretStr | None = Field(default=None, repr=False)
    groq_model: str = "openai/gpt-oss-20b"
    parent_links_enabled: bool = False

    @model_validator(mode="after")
    def production_settings(self):
        if self.app_env.strip().lower() in {"production", "prod"}:
            key = self.jwt_secret.get_secret_value().strip()
            if len(key) < 32 or len(set(key)) < 12 or any(
                word in key.lower() for word in ("change-me", "replace-me", "example", "placeholder")
            ):
                raise ValueError("Use a randomly generated private JWT signing key")
            if any(not origin.strip().startswith("https://") or "*" in origin
                   for origin in self.cors_origins.split(",")):
                raise ValueError("Configure explicit HTTPS frontend origins")
        return self

    @property
    def sqlalchemy_url(self):
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


settings = Settings()
