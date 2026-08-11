from pydantic import BaseModel, Field


class SpeechTranscriptionResponse(BaseModel):
    text: str = Field(..., examples=["open notepad"])
