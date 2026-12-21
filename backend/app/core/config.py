from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    GROQ_API_KEY: str
    DATABASE_URL: str = "sqlite:///./leads.db"
    LOG_LEVEL: str = "INFO"
    ADMIN_API_KEY: str = "dev-secret"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()