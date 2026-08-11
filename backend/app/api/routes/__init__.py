from fastapi import APIRouter

from app.api.routes.command import router as command_router
from app.api.routes.plugins import router as plugins_router
from app.api.routes.root import router as root_router
from app.api.routes.speech import router as speech_router

api_router = APIRouter()
api_router.include_router(root_router)
api_router.include_router(command_router)
api_router.include_router(plugins_router)
api_router.include_router(speech_router)
