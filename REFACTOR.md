# Refactor J.A.R.V.I.S.

## Goal
Split the current monolithic **J.A.R.V.I.S.** project into two separate projects:
- A **Python backend** that owns all heavy logic, external integrations and data persistence.
- A **Rust + GTK front‑end** that renders the UI and talks to the backend via a JSON REST/gRPC API.

The following report maps each existing module or feature to the component where it should live in the new architecture.

---

## 1. Current Project Overview (quick recap)
| Layer | Path(s) | Responsibility |
|-------|---------|----------------|
| **Entry point** | `main.py`, `jarvis.py` | Bootstrap, start GUI. |
| **Core logic** | `core/*.py` | Audio capture/Whisper, LLM inference, TTS, threading, event wiring.|
| **Workers** | `core/worker_*.py` | Threaded implementation of audio/IA/voice pipelines.| 
| **GUI / Interface** | `interface/janela.py`, `app.py` + assets | Qt widgets, animations and UI layout. |
| **High‑level modules** | `modules/*.py` (sistema, noticias, aprendizado, atualizador…) | Feature logic: system telemetry, news feeds, learning store, update checker, media control.| 
| **Configuration & metadata** | `config.example.py`, `version.json` | Runtime settings and version info. |

---

## 2. Suggested Split
### Python Backend (service)
All code that talks to hardware, external APIs, heavy computation or manages persistent state stays here.
```
├─ backend/                # New folder for the service
│   ├─ app.py              # FastAPI / Flask main file
│   ├─ audio.py            # Whisper capture & streaming endpoint
│   ├─ llm.py              # OpenAI/Qwen inference
│   ├─ tts.py              # gTTS/pyttsx3 wrapper, `/speak`
│   ├─ system.py           # psutil telemetry, `/system?query=…`
│   ├─ news.py             # fetch headlines, `/news`
│   ├─ discovery.py        # learning store, `/discoveries`
│   ├─ update.py           # download & hash verification, `/updates`
│   └─ config.py           # read/write user settings
```
Endpoints (JSON over HTTP):
- `GET /status` – current assistant state.
- `POST /chat` – send last spoken text, receive reply + meta data.
- `POST /speak?text=…` – play TTS or return audio blob.
- `POST /listen` – start Whisper stream (optional long‑poll or websockets).
- `GET  /system?query=cpu|ram|battery|disk|ip …`
- `GET  /news?limit=n`
- `PATCH/PUT /config {key: value}`
- `GET  /updates` – latest version info, download URL.

### Rust + GTK Front‑end (client)
All UI code, event handling and user interaction moves here. It consumes the backend API.
```
├─ frontend/
│   ├─ src/main.rs        # gtk-rs application entry point
│   ├─ ui/                # Gtk widgets: Window, panels, custom drawing
│   │   └─ holo_core.rs   # Rotating core widget (port of JanelaJarvis)
│   ├─ api_client.rs     # HTTP client wrapper (reqwest) for all endpoints
│   └─ audio_playback.rs  # Play MP3 blobs from /speak via rodio
```
Key responsibilities:
- Render the *holographic* UI – background gradient, rotating core, status panels.
- Show system telemetry received from `/system`.
- Display chat transcript and assistant replies.
- Trigger audio capture by calling backend `/listen`, then stream recognized text back to UI.
- Send user‑typed commands via `/chat` (when mic is off).
- Handle updates: call `/updates`, show changelog, download & install if necessary.

---

## 3. How the Pieces Fit Together
```mermaid
flowchart TD
    subgraph Frontend[Rust + GTK]
        UI[GTK Window] -->|HTTP| API(API Client)
        API-->|POST /listen| Backend(Backend Service)
        API-->|GET /status, GET /system, GET /news, ...| Backend
        UI-.->UIElements
    end
    subgraph Backend[Python Service]
        App[(FastAPI)] --> Logic((Core modules))
        Logic--> Audio(audio.py)
        Logic--> LLM(llm.py)
        Logic--> TTS(tts.py)
        Logic--> System(system.py)
        Logic--> News(news.py)
        Logic--> Discovery(discovery.py)
        Logic--> Update(update.py)
    end
```
*The frontend talks to the backend only through HTTP. The backend owns all business logic and external integrations.*

---

## 4. Migration Checklist (high‑level)
1. **Backend scaffolding** – create `backend/app.py` with FastAPI, add health endpoint.
2. **Port core modules to the new service** – copy/adjust file structure, replace Qt signals with async event handlers.
3. **Expose required endpoints** – start with `/status`, `/chat`, `/speak`. Use FastAPI’s background tasks for long‑running operations (audio capture).
4. **Re‑implement UI in GTK** – begin by translating `janela.py` to gtk-rs widgets; keep the color palette and layout.
5. **Add API client in Rust** – use `reqwest`/`serde_json`; test against local backend.
6. **Replace Qt signals with channel callbacks** – e.g., when `/chat` returns, push to UI thread via glib::MainContext.
7. **Handle audio playback** – either let the backend play directly or stream MP3 to Rust and use `rodio`.
8. **Persist config & learning data on backend side** – move JSON files to a dedicated folder; expose `/config` endpoint for UI editing.
9. **Implement update flow** – call `/updates`, download ZIP, unzip in a temp dir, optionally replace binaries (keep simple at first).
10. **Testing** – unit tests in Python + integration test that the Rust client talks to the service.

---

## 5. Things to Watch Out For
| Issue | Mitigation |
|-------|------------|
| Whisper latency | Run `/listen` as a streaming endpoint; consider websockets or Server‑Sent Events for low‑latency updates.| 
| TTS audio delivery | Return an MP3 URL or binary blob; let Rust stream it with `rodio`. Ensure CORS if needed. |
| Thread safety in backend | Use FastAPI’s async/await and proper thread‑safe queues instead of Qt signals. |
| Cross‑platform binary size | Keep GTK front‑end as small as possible (use minimal dependencies). |

---

## 6. Resources & References
- [Rust + GTK](https://gtk-rs.org/) – Official bindings.
- [FastAPI](https://fastapi.tiangolo.com/) – Modern async Python web framework.
- [rodio](https://crates.io/crates/rodio) – Cross‑platform audio playback in Rust.
- [OpenAI API / Qwen](https://docs.openaichat.dev/) – For LLM calls.
- [Whisper](https://github.com/openai/whisper) – Python wrapper; no stable Rust alternative yet.

---

## 7. Next Steps for the Team
1. **Assign roles** – e.g., one person focuses on backend API, another on GTK porting.
2. **Create issue backlog** – list each endpoint and UI component as a separate task.
3. **Set up CI/CD** – build Rust binary (Linux/Windows/macOS) and publish as part of the update flow.
