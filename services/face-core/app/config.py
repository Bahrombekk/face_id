from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str
    REDIS_URL: str
    PORT: int = 8003
    FACE_MODEL: str = "buffalo_l"
    SIMILARITY_THRESHOLD: float = 0.45
    LOG_REDIS_CHANNEL: str = "audit_logs"
    # Default YO'Q — o'rnatilmasa servis ishga tushmaydi (fail closed).
    # Auth imzolagan admin JWT'ni tekshirish uchun u bilan bir xil sir kerak.
    JWT_SECRET: str
    CORS_ORIGINS: str = "*"

    # Retention: snapshot rasmlar og'ir — 15 kundan keyin o'chadi;
    # audit_logs statistika (7/30/90 kun) uchun 90 kun saqlanadi.
    SNAPSHOT_RETENTION_DAYS: int = 15
    AUDIT_LOG_RETENTION_DAYS: int = 90

    # Statistika kun/soat chegaralari uchun mahalliy vaqt zonasi
    STATS_TIMEZONE: str = "Asia/Tashkent"

    # Luxand Cloud liveness (ikkinchi fikr) — bo'sh bo'lsa qatlam o'chiq.
    # Bepul kvota ~100 so'rov/oy — shuning uchun sessiyaga faqat 1 marta chaqiriladi.
    LUXAND_TOKEN: str = ""


settings = Settings()
