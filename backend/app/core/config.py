from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
    jwt_secret: SecretStr = Field(min_length=32)
    jwt_expire_minutes: int = Field(default=480, gt=0)
    cors_origins: str = "http://localhost:5173"
    timezone: str = "Asia/Kolkata"
    gst_rate: int = 18
    ai_enabled: bool = False

    @property
    def sqlalchemy_url(self):
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)


settings = Settings()
