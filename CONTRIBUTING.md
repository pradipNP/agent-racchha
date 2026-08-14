# Contributing to Racchha AI

Thank you for helping build a Windows computer-use assistant. Racchha is experimental and ambitious. Useful contributions are small, tested, and respectful of the safety model.

Read [docs/architecture.md](docs/architecture.md) and [docs/development.md](docs/development.md) before large changes.

## Ground rules

Do **not** introduce:

- arbitrary shell, PowerShell, or CMD execution
- unrestricted coordinate clicking
- secrets, API keys, or real `.env` files
- destructive automation without going through the action validator and safety policy
- IoT functionality
- bypasses of `parse_goal_actions` / `validate_action`

Gemini (and any planner) may only emit **validated structured actions**. Natural language stays flexible. The internal action vocabulary stays controlled.

## Workflow

1. Fork the repository.
2. Clone your fork.
3. Create a branch from `master` (or `main` after the default branch is renamed):
   ```bash
   git checkout -b feat/short-description
   ```
4. Install dependencies (Windows 10/11):
   ```bash
   npm run install:all
   pip install -r tests/requirements.txt
   ```
5. Copy `backend/.env.example` to `backend/.env` and fill placeholders locally. Never commit `.env`.
6. Run the backend:
   ```bash
   npm run dev:backend
   ```
7. Run the frontend / Electron shell:
   ```bash
   npm run dev:frontend
   ```
   Or run both: `npm run dev`
8. Run tests before and after your change:
   ```bash
   python -m pytest tests/backend
   npm test --prefix frontend -- --run
   npm run build --prefix frontend
   ```
9. Make the smallest change that solves the issue.
10. Add or update tests when behavior changes.
11. Run the full regression suite again.
12. Commit with a message that explains **why**.
13. Push your branch to your fork.
14. Open a pull request using the template. Link the issue.

## Coding standards

- Match the style of the surrounding module.
- Prefer typed models and explicit validation over stringly-typed shortcuts.
- Keep session context compact. Do not persist full UI trees or screenshots in conversational context.
- Do not rewrite Phase 0–2E architecture unless the issue is an explicit architecture change.
- Do not modify the speech pipeline or frontend listening flow unless the issue is specifically about those areas.
- Python: type hints, dataclasses, and existing dependency-injection patterns in `backend/app/dependencies.py`.
- TypeScript: keep Electron main/preload/renderer boundaries intact.

## Tests

Backend tests live in `tests/backend/` and import the FastAPI app via `pytest.ini` `pythonpath`.

Frontend tests are Vitest files next to source under `frontend/src/**/*.test.ts`.

Windows desktop verification scripts under `backend/scripts/` are **manual / local**. Do not assume they run in Linux CI.

## Pull requests

- One concern per PR when possible.
- Include tests for bug fixes and behavior changes.
- Update docs if you change developer setup or architecture.
- Expect review questions about safety, validation, and test coverage.

## Issue selection

Start with labels such as `good first issue`, `documentation`, or `testing`. Draft ideas are listed in [docs/github-issues.md](docs/github-issues.md). Comment on the GitHub issue before starting larger work.

## License

By contributing, you agree that your contributions are licensed under the MIT License in [LICENSE](LICENSE).
