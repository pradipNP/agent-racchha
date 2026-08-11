# Speech Recognition — Sprint 7

Sprint 7 adds **push-to-talk speech recognition** to Racchha AI. Speech is isolated behind a `SpeechRecognizer` interface so the recognition engine can be swapped without changing routes, services, or the command pipeline.

## Architecture

```
Microphone (hold button)
    ↓
React MediaRecorder          ← records only while button is pressed
    ↓
POST /speech/transcribe      ← backend speech module
    ↓
Display recognized text
    ↓
POST /command                ← existing pipeline (unchanged)
    ↓
Display plugin response
```

## Backend Module Layout

```
backend/app/core/speech/
├── protocol.py       # SpeechRecognizer interface
├── recognizer.py     # SpeechRecognitionAdapter (default)
└── errors.py         # Typed speech errors
```

## API

### `POST /speech/transcribe`

Upload push-to-talk audio as multipart form data.

**Request**

```
Content-Type: multipart/form-data
Field: audio=<binary audio file>
```

**Response**

```json
{
  "text": "open notepad"
}
```

**Error codes**

| Status | Meaning |
|--------|---------|
| 400 | Invalid or unsupported audio |
| 422 | Audio understood but no speech detected |
| 503 | Recognition service unavailable (network/API) |

## Platform Requirements

### Backend (all platforms)

| Dependency | Purpose |
|------------|---------|
| `SpeechRecognition` | Python wrapper for speech-to-text engines |
| `pydub` | Converts browser `webm`/`ogg` recordings to WAV |
| `python-multipart` | FastAPI file upload support |

### FFmpeg (required for non-WAV uploads)

`pydub` uses **FFmpeg** to decode browser recordings (`audio/webm`, `audio/ogg`).

Install FFmpeg and ensure it is on your `PATH`:

- **Windows:** `winget install Gyan.FFmpeg` or download from [ffmpeg.org](https://ffmpeg.org/)
- **macOS:** `brew install ffmpeg`
- **Linux:** `sudo apt install ffmpeg`

WAV uploads work without FFmpeg.

### Internet connection

The default `SpeechRecognitionAdapter` uses **Google's free Web Speech API** via the `SpeechRecognition` library. This requires an active internet connection. No local AI/LLM models are used.

### Microphone permissions

The Electron/React app requests microphone access through the browser `MediaRecorder` API when the user first presses the talk button. Grant permission when prompted.

## Replacing the Recognizer

Implement the `SpeechRecognizer` protocol:

```python
class WindowsSapiRecognizer:
    def transcribe(self, audio_bytes: bytes, content_type: str | None = None) -> str:
        ...
```

Wire it in `dependencies.py`:

```python
def get_speech_recognizer() -> SpeechRecognizer:
    return WindowsSapiRecognizer()
```

`SpeechService` and `POST /speech/transcribe` remain unchanged.

## Frontend Push-to-Talk

- **Hold** the microphone button to record
- **Release** to stop recording and send audio to the backend
- Recognized text and command results appear in the UI

No wake-word detection, continuous listening, or text-to-speech is included in this sprint.

## Unchanged Components

- Command Engine
- Plugin Manager
- NLP layer
- Context Engine

Speech feeds into the existing `/command` endpoint as plain text.
