from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    REDIS_URL: str
    AUTH_SERVICE_URL: str
    ORG_SERVICE_URL: str
    FACE_CORE_URL: str
    PORT: int = 8000
    CORS_ORIGINS: str = "*"

    class Config:
        env_file = ".env"


settings = Settings()
