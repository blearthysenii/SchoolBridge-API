from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    SECRET_KEY: str
    DATABASE_URL: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REMEMBER_ME_ACCESS_TOKEN_EXPIRE_DAYS: int = 7

    GOOGLE_CLIENT_ID: str

    RESEND_API_KEY: str | None = None
    RESEND_FROM_EMAIL: str | None = None
    OPENAI_API_KEY: str | None = None
    AI_MODEL: str = "gpt-4o-mini"

    CORS_ORIGINS: str = "http://localhost:5173"
    AUTO_CREATE_TABLES: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore"
    )


settings = Settings()
