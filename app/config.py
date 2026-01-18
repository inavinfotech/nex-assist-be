from pydantic_settings import BaseSettings, SettingsConfigDict

SESSION_LIMIT = 10        # messages
SESSION_WINDOW = 60       # seconds

COMPANY_LIMIT = 200       # messages
COMPANY_WINDOW = 60       # seconds

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )

settings = Settings()
