from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    GEMINI_API_KEY: str
    API_URL: str = "http://127.0.0.1:8000"
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    GEMINI_TIMEOUT_SECONDS: float = 30.0
    GEMINI_MAX_RETRIES: int = 2
    # "local" uses sentence-transformers; "gemini" uses Gemini embeddings (low RAM, good for free tiers).
    EMBEDDING_BACKEND: str = "local"
    GEMINI_EMBEDDING_MODEL: str = "gemini-embedding-001"

    model_config = SettingsConfigDict(env_file=".env")


settings = Settings()
