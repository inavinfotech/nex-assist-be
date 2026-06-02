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

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()
