import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.organization import router as org_router
from app.db.database import engine, Base
from app.config import settings
import app.models.organization  # noqa

_docs_url = "/docs" if os.getenv("ENVIRONMENT", "development") != "production" else None

app = FastAPI(title="Organization Service", version="1.0.0", docs_url=_docs_url)

_cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(org_router)


@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "organization"}
