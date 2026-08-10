from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    PORT: int = 8001
    CORS_ORIGINS: str = "*"
    COOKIE_DOMAIN: str = ""
    COOKIE_SECURE: bool = False

    # Boshlang'ich admin — startup'da yaratiladi (agar hech qanday admin yo'q bo'lsa).
    # Parol env orqali beriladi; kodda/DB seed'da hardcoded emas.
    ADMIN_USERNAME: str = "ndt"
    ADMIN_EMAIL: str = "admin@ndt.com"
    ADMIN_PASSWORD: str = ""  # bo'sh bo'lsa bootstrap o'tkazib yuboriladi

    class Config:
        env_file = ".env"


settings = Settings()
