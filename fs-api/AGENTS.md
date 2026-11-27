# AGENTS.md

## Commands
- Use `uv` for all Python work. `.python-version` pins 3.14 and `pyproject.toml` requires `>=3.14`; don't use bare `python`/`pip`.
- `uv.lock` is committed. Add deps with `uv add <pkg>` (updates pyproject + lock); sync with `uv sync`.
- Run the API from the repo root: `uv run python main.py` (uses `uvicorn.run` with `config.settings.host/port`) or `uv run uvicorn main:app --reload`.
- Smoke check after changes: `uv run python -c "from main import app; print(app.title)"` → `FS API`.
- There is **no test suite** and no pytest/ruff/mypy/httpx/CI config. `.cursor/rules/project-rules.mdc` says "run relevant tests", but none exist; use the import check plus a request to `GET /` instead.

## Layout quirks
- The FastAPI app is the **root-level `main.py`** (`app`, one `GET /`). `config.py` holds a frozen `Settings` singleton (title/version/description/host/port) with hardcoded defaults — no env-var loading. `utils.py` holds `build_welcome_message`.
- `src/fs_api/__init__.py` is **not** the API: its `main()` only prints `Hello from fs-api!` and backs the `fs-api` console script (`uv run fs-api`). Don't add routes there and don't expect that command to start a server.
- Keep app init/routes in `main.py`, config in `config.py`, helpers in `utils.py` — also enforced by the always-apply `.cursor/rules/project-rules.mdc`.

## Constraints
- Don't unnecessarily change existing API behavior, don't modify unrelated files, and explain important changes (from `.cursor/rules/project-rules.mdc`).
