from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import api_router
from app.core.config import settings
from app.dependencies import shutdown_plugins


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    shutdown_plugins()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Racchha AI backend API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
