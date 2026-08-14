# Development

Racchha is developed on **Windows 10/11**. Native dependencies (`pywin32`, `uiautomation`, WinRT speech) are not intended for Linux CI.

## Prerequisites

- Git
- Python 3.11+ (3.12 is used in CI)
- Node.js 20+
- npm
- Google Gemini API access for full intent/goal/replan behavior
- Google Chrome if you are working on CDP browser workflows
- Optional: ffmpeg on `PATH` or `FFMPEG_PATH` for WebM/Opus transcription

## Install

From the repository root:

```bash
npm run install:all
pip install -r tests/requirements.txt
```

Copy `backend/.env.example` to `backend/.env` and set placeholders:

```
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=your_gemini_model_here
```

Never commit `.env`.

## Run

```bash
npm run dev
```

This starts:

1. FastAPI at `http://127.0.0.1:8000` (`npm run dev:backend`)
2. Vite + Electron (`npm run dev:frontend`)

Backend only:

```bash
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## Tests

Backend (from repo root):

```bash
python -m pytest tests/backend
```

`pytest.ini` sets `pythonpath` to `backend` and `tests/backend`.

Frontend:

```bash
npm test --prefix frontend -- --run
npm run build --prefix frontend
```

Manual Windows scripts (not CI):

- `backend/scripts/verify_semantic_ui.py`
- `backend/scripts/verify_observation.py`
- `backend/scripts/verify_goal_scenarios.py`

These can change the local desktop (Notepad, Explorer). Close personal work first.

## Project layout (where to edit)

| Area | Path |
| --- | --- |
| HTTP API | `backend/app/api/` |
| Intent / Gemini | `backend/app/core/intent/` |
| Goals / replan | `backend/app/core/goal/` |
| Computer control | `backend/app/core/computer_control/` |
| Observation | `backend/app/core/observation/` |
| Session context | `backend/app/core/context/` |
| Chrome/CDP | `backend/app/core/automation/` |
| Plugins / legacy commands | `backend/app/core/plugins/` |
| Speech / TTS | `backend/app/core/speech/` |
| DI | `backend/app/dependencies.py` |
| Electron | `frontend/electron/` |
| React UI / listening | `frontend/src/` |
| Tests | `tests/backend/`, `frontend/src/**/*.test.ts` |

## Suggested workflow

1. Pick an issue (`good first issue` if you are new).
2. Write or extend a failing test when possible.
3. Implement the smallest fix.
4. Run backend + frontend tests.
5. Open a PR with the template.

Do not implement Phase 3+ features in an unrelated PR. Do not expand the system into a hardcoded NL phrase map (`if "usme": explorer()`). Context + Gemini should resolve references.
