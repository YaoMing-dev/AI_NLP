from pathlib import Path
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str

    # App
    APP_NAME: str = "Medical NER API"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"
    SQL_ECHO: bool = False

    # Security
    SECRET_KEY: str

    # CORS
    ALLOWED_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    # .env next to app/ (backend/.env), independent of the working directory
    model_config = SettingsConfigDict(env_file=Path(__file__).resolve().parents[1] / ".env", case_sensitive=True)

    @model_validator(mode="after")
    def _reject_weak_secret_in_production(self):
        weak = {"", "your-secret-key-change-in-production", "change-this-in-production",
                "dev-secret-key-change-in-production", "change_me"}
        if self.ENVIRONMENT == "production" and (self.SECRET_KEY in weak or len(self.SECRET_KEY) < 32):
            raise ValueError("SECRET_KEY must be a random string of at least 32 characters in production")
        return self


settings = Settings()
