from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_command_service
from app.domain.schemas.command import CommandRequest, CommandResponse
from app.services.command_service import CommandService, map_command_error

router = APIRouter(prefix="/command", tags=["commands"])


@router.post("", response_model=CommandResponse, response_model_exclude_none=True)
def execute_command(
    request: CommandRequest,
    service: CommandService = Depends(get_command_service),
) -> CommandResponse:
    try:
        return service.execute(request)
    except Exception as exc:
        try:
            mapped = map_command_error(exc)
        except Exception:
            raise HTTPException(status_code=500, detail="Internal server error") from exc

        raise HTTPException(status_code=mapped.status_code, detail=str(mapped)) from exc
