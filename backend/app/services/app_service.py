from app.core.config import settings
from app.domain.schemas.app_info import AppInfoResponse


class AppService:
    def get_app_info(self) -> AppInfoResponse:
        return AppInfoResponse(
            name=settings.app_name,
            version=settings.app_version,
            status="running",
        )
