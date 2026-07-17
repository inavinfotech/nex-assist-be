from pydantic_settings import BaseSettings, SettingsConfigDict

SESSION_LIMIT = 10        # messages
SESSION_WINDOW = 60       # seconds

COMPANY_LIMIT = 200       # messages
COMPANY_WINDOW = 60       # seconds

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    TENANT_DATABASE_FOLDER: str = "NexaDB/tenants"
    OPENAI_API_KEY: str | None = None

    SUPER_ADMIN_EMAIL: str
    SUPER_ADMIN_PASSWORD: str

    ALLOWED_ORIGINS: str
    ENVIRONMENT: str
    PAYMENT_PORTAL_URL: str = "http://localhost:8080/api/v1"
    PAYMENT_PORTAL_APP_KEY: str = ""
    PAYMENT_PORTAL_APP_SECRET: str = ""

    # RAG Configuration
    CHROMA_DB_FOLDER: str = "NexaDB/chroma"
    UPLOADS_FOLDER: str = "NexaDB/uploads"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    RAG_CHUNK_SIZE: int = 500
    RAG_CHUNK_OVERLAP: int = 50
    RAG_TOP_K: int = 5
    MAX_UPLOAD_SIZE_MB: int = 10

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()
