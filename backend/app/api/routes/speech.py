from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.speech.errors import (
    SpeechAudioFormatError,
    SpeechDecoderUnavailableError,
    SpeechRecognitionError,
    SpeechServiceUnavailableError,
    SpeechTranscriptionError,
)
from app.dependencies import get_speech_service
from app.domain.schemas.speech import SpeechTranscriptionResponse
from app.services.speech_service import SpeechService

router = APIRouter(prefix="/speech", tags=["speech"])


@router.post("/transcribe", response_model=SpeechTranscriptionResponse)
async def transcribe_audio(
    audio: UploadFile = File(..., description="Push-to-talk audio recording"),
    service: SpeechService = Depends(get_speech_service),
) -> SpeechTranscriptionResponse:
    audio_bytes = await audio.read()

    try:
        return service.transcribe(audio_bytes, audio.content_type)
    except SpeechAudioFormatError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except SpeechDecoderUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SpeechTranscriptionError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SpeechServiceUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SpeechRecognitionError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
