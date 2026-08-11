from pydantic import BaseModel, Field


class AppInfoResponse(BaseModel):
    name: str = Field(..., examples=["Racchha AI"])
    version: str = Field(..., examples=["0.1.0"])
    status: str = Field(..., examples=["running"])
