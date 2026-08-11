from pydantic import BaseModel, Field


class CommandRequest(BaseModel):
    command: str = Field(..., min_length=1, examples=["open chrome"])


class CommandResultItem(BaseModel):
    command: str = Field(..., examples=["hello raksha"])
    plugin: str = Field(..., examples=["ConversationPlugin"])
    status: str = Field(..., examples=["success"])
    message: str = Field(..., examples=["Hello! How can I help you today?"])


class CommandResponse(BaseModel):
    plugin: str = Field(..., examples=["ChromePlugin"])
    status: str = Field(..., examples=["success"])
    message: str = Field(..., examples=["Command executed"])
    results: list[CommandResultItem] | None = Field(
        default=None,
        description="Present when multiple commands were executed from one utterance.",
    )
