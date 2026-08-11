from fastapi import APIRouter, Depends

from app.domain.schemas.app_info import AppInfoResponse
from app.services.app_service import AppService

router = APIRouter(tags=["root"])


def get_app_service() -> AppService:
    return AppService()


@router.get("/", response_model=AppInfoResponse)
def read_root(service: AppService = Depends(get_app_service)) -> AppInfoResponse:
    return service.get_app_info()
