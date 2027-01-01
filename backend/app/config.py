from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "BidFusion AI"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True

    DATABASE_URL: str
    DATABASE_URL_SYNC: str

    QDRANT_URL: str = "http://localhost:6333"

    REDIS_URL: str = "redis://localhost:6379/0"

    MINIO_HOST: str = "localhost"
    MINIO_PORT: int = 9000
    MINIO_ROOT_USER: str = "bidfusion"
    MINIO_ROOT_PASSWORD: str = "bidfusion_minio_2024"
    MINIO_BUCKET: str = "bidfusion-files"

    JWT_SECRET_KEY: str = "bidfusion-jwt-secret-change-in-production-2024"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    VNPT_API_BASE_URL: str = "https://api.vnpt.ai/v1"
    VNPT_API_KEY: str = ""

    API_KEY: str = ""  # Primary Gemini API key
    API_KEY_BACKUP: str = ""  # Optional single backup Gemini API key
    GEMINI_API_KEY: str = ""  # Optional alias for API_KEY
    GEMINI_API_KEYS: str = ""  # Optional comma-separated list of Gemini API keys for auto-rotation
    GEMINI_EMBED_MODEL: str = "gemini-embedding-001"
    GEMINI_EMBED_DIM: int = 3072

    # VNPT SmartBot
    SMARTBOT_ACCESS_TOKEN: str = ""
    SMARTBOT_BOT_ID: str = ""
    SMARTBOT_TOKEN_ID: str = ""
    SMARTBOT_TOKEN_KEY: str = ""
    SMARTBOT_URL: str = "https://assistant-stream.vnpt.vn/v1/conversation"

    # Azure AI (optional, legacy)
    AZURE_DI_ENDPOINT: str = ""
    AZURE_DI_KEY: str = ""

    # LLM provider: "gemini" or "smartbot"
    LLM_PROVIDER: str = "gemini"

    BACKEND_CORS_ORIGINS: str = "http://localhost:3000"

    @property
    def gemini_api_keys(self) -> list[str]:
        keys: list[str] = []
        pool = [p.strip() for p in (self.GEMINI_API_KEYS or "").split(",") if p.strip()]
        for raw in [*pool, self.API_KEY, self.GEMINI_API_KEY, self.API_KEY_BACKUP]:
            k = (raw or "").strip()
            if k and k not in keys:
                keys.append(k)
        return keys

    @property
    def gemini_api_key(self) -> str:
        keys = self.gemini_api_keys
        return keys[0] if keys else ""

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.BACKEND_CORS_ORIGINS.split(",")]


settings = Settings()
