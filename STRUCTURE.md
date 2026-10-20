# Project Folder Structure

This document provides an at‑glance description of how the repository is organized after the refactor into two independent projects: a **Python FastAPI backend** and a **Rust GTK front‑end**. The layout keeps shared assets in one place so both sides can bundle them during build time.

```
JARVIS/
├─ backend/            # Python service – core logic + API endpoints
│   ├─ core/          # Pure business modules (audio, AI, system telemetry, news)
│   │   └── ...       
│   ├─ services/      # FastAPI routers that expose the `core` APIs
│   │   └── ...
│   ├─ config/        # Settings via Pydantic BaseSettings (env vars)
│   └─ tests/         # Unit‑level test suite for backend code
├─ frontend/           # Rust GTK4 GUI application
│   └─ src/
│       ├─ main.rs    # UI + HTTP client that talks to the backend
│       └─ ui/        # Glade or builder files if used
└─ assets/             # Shared resources (icons, fonts, TTS models)
```

## Backend (`backend/`)
- **core/** – Implementations of core logic: audio capture with Whisper, text‑to‑speech via Piper, AI inference through Ollama/OpenAI, system telemetry and RSS news fetching. These modules contain no external I/O and are trivial to unit test.
- **services/** – FastAPI routers that translate the `core` APIs into JSON endpoints (`/chat`, `/audio`, `/speak`, `/system`, `/news`). All protected routes require a header `X‑JARVIS‑KEY` set from an environment variable.
- **config/** – A Pydantic settings module holding values such as `API_KEY`, `OLLAMA_HOST`, etc. The app reads these at startup and passes them to the routers.
- **tests/** – Tests for the core modules (and optionally integration tests against FastAPI).

## Front‑end (`frontend/`)
The GUI is a self‑contained Rust binary built with GTK4:
- `src/main.rs`: Builds the UI, handles user input and makes async HTTP calls to the backend. The front‑end can also play TTS audio received from `/speak`.
- `src/ui/`: Optional folder for Glade XML files or any other UI assets.

## Shared Assets (`assets/`)
All static resources that both projects may need (icons, fonts, pre‑trained neural TTS models) are stored here. The Rust build script can copy them into the binary’s data directory during `cargo build`, and the Python backend will access them relative to its root.

---
### Getting Started
1. **Set environment variables** – e.g., export `JARVIS_API_KEY=…` for authentication.
2. **Backend**: `cd backend && poetry install && uvicorn app:app --reload`
3. **Front‑end**: `cd frontend && cargo build --release` (requires GTK development libraries).

Feel free to tweak the layout or add new folders as your architecture evolves. This document serves as a reference for current structure and rationale.
