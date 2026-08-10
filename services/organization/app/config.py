from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    DATABASE_URL: str
    REDIS_URL: str
    PORT: int = 8002
    # Default YO'Q — o'rnatilmasa servis ishga tushmaydi (fail closed).
    # Auth bilan bir xil sirni ishlatishi shart (u imzolaydi, bu tekshiradi).
    JWT_SECRET: str
    CORS_ORIGINS: str = "*"


settings = Settings()
