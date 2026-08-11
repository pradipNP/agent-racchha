from pydantic import BaseModel, Field


class PluginInfoResponse(BaseModel):
    name: str = Field(..., examples=["ChromePlugin"])
    version: str = Field(..., examples=["1.0.0"])
    description: str = Field(..., examples=["Handles Chrome-related commands"])
    supported_commands: list[str] = Field(..., examples=[["open chrome"]])
