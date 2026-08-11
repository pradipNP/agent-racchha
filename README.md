# Racchha AI

**Racchha AI** is an AI-powered desktop operating assistant. This repository contains the Sprint 1 foundation: a React + Electron desktop shell with a FastAPI backend.

## Tech Stack

| Layer    | Technologies                          |
| -------- | ------------------------------------- |
| Desktop  | React, TypeScript, Vite, Electron     |
| Backend  | Python, FastAPI, Uvicorn              |

## Project Structure

```
Racchha/
├── backend/                 # FastAPI backend (clean architecture)
│   ├── app/
│   │   ├── api/             # HTTP routes and controllers
│   │   ├── core/            # Configuration and shared settings
│   │   ├── domain/          # Pydantic schemas and domain models
│   │   ├── services/        # Business logic
│   │   └── main.py          # Application entry point
│   └── requirements.txt
├── frontend/                # React + Electron desktop app
│   ├── electron/            # Electron main & preload processes
│   ├── src/
│   │   ├── api/             # Backend HTTP client
│   │   ├── components/      # UI components
│   │   └── types/           # Shared TypeScript types
│   ├── index.html
│   └── vite.config.ts
├── docs/                    # Project documentation
└── package.json             # Root dev orchestration
```

## Prerequisites

- **Node.js** 20+
- **Python** 3.11+
- **npm**

## Setup

```bash
# Install all dependencies
npm run install:all
```

Or step by step:

```bash
npm install
npm install --prefix frontend
pip install -r backend/requirements.txt
```

## Development

Start the backend, Vite dev server, and Electron in one command:

```bash
npm run dev
```

This will:

1. Start FastAPI at `http://127.0.0.1:8000`
2. Start the Vite dev server at `http://localhost:5173`
3. Launch the Electron desktop window automatically

## API

### `GET /`

Returns application status:

```json
{
  "name": "Racchha AI",
  "version": "0.1.0",
  "status": "running"
}
```

## Sprint 1 Scope

This sprint establishes the project foundation only. It does **not** include AI, voice, memory, authentication, or databases.

## License

See [LICENSE](./LICENSE) in the repository root.
