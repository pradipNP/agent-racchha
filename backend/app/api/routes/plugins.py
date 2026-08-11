from fastapi import APIRouter, Depends

from app.dependencies import get_plugin_service
from app.domain.schemas.plugin import PluginInfoResponse
from app.services.plugin_service import PluginService

router = APIRouter(prefix="/plugins", tags=["plugins"])


@router.get("", response_model=list[PluginInfoResponse])
def list_plugins(
    service: PluginService = Depends(get_plugin_service),
) -> list[PluginInfoResponse]:
    return service.list_plugins()
