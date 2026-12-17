from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.core.config import settings
from app.db.session import Base, engine
from app.models.user import User  # noqa: F401 - registers the model with SQLAlchemy metadata


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Create mapped tables when the development app starts."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, version="0.2.0", lifespan=lifespan)

origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(users_router)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Simple endpoint for local startup and container health checks."""
    return {"status": "ok", "service": "taskflow-api"}
