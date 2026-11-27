# CleanAir Companion

GenAI-powered environmental health companion helping urban households, parents, older adults, and community groups (RWAs, schools, neighborhood associations) cope with winter smog and urban air pollution.

## Quick Start

1. **Install dependencies** (Python 3.12 + `uv`):
   ```powershell
   cd d:\projects\hackathon\cleanair-companion
   uv sync
   ```
2. **Optional environment configuration**:
   Copy `.env.example` to `.env` and optionally set `GEMINI_API_KEY` (or `OPENAI_API_KEY`) and `WAQI_TOKEN`.
   - Without API keys, the app runs seamlessly using **Open-Meteo Air Quality & Weather** (keyless public API) and the **grounded scientific synthesis engine** (`grounded-evidence-engine-v1`), with an automatic safe winter-smog fallback if the network is offline.
3. **Run the web app** (serves both FastAPI backend + mobile-first React/Tailwind PWA):
   ```powershell
   uv run uvicorn backend.main:app --host 127.0.0.1 --port 8000
   ```
   Open `http://127.0.0.1:8000`.
## Run Tests
   ```powershell
   uv run pytest -v
   ```

## Deploy Live (Free Cloud Hosting)
Once pushed to GitHub, deploy the live MVP directly via **Render** (uses [render.yaml](render.yaml)) or **Railway / Google Cloud Run** (uses [requirements.txt](requirements.txt) & [Procfile](Procfile)):
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- **Optional env vars:** `GEMINI_API_KEY` (or `OPENAI_API_KEY`), `WAQI_TOKEN` (live Open-Meteo works without any key).

## PromptWars Virtual (Challenge 6) Checklist
- [x] **Public GitHub Repo** (`.gitignore` excludes `.venv/`, `.pytest_cache/`, `__pycache__/`, `.env`)
- [x] **Architecture & Prompt Strategy** ([DELIVERABLES.md](DELIVERABLES.md))
- [x] **Technical Blog Post** ([BLOG_POST.md](BLOG_POST.md))
- [ ] **Live Deployment Link** (Deploy from your GitHub repo using `render.yaml` / `Procfile`)
- [ ] **LinkedIn Build-in-Public Post** + Submit links on Hack2skill portal

## Key Files
- [backend/main.py](backend/main.py): FastAPI REST endpoints & static PWA hosting
- [backend/schemas.py](backend/schemas.py): Strict Pydantic & JSON Schema models
- [backend/prompts.py](backend/prompts.py): System prompts & medical red-flag safety checks
- [backend/air_quality.py](backend/air_quality.py): Open-Meteo / WAQI live AQI + weather/wind + safe fallback
- [backend/planner.py](backend/planner.py): LLM structured JSON planner + grounded fallback engine
- [backend/chat.py](backend/chat.py): Profile & AQI-grounded Q&A assistant
- [backend/community.py](backend/community.py): RWA/school/workplace advisories & neighborhood checklist
- [frontend/index.html](frontend/index.html) & [frontend/app.js](frontend/app.js): Mobile-first React 18 + Tailwind PWA (English & Hindi, offline cache, color-blind-safe AQI tokens)
- [DELIVERABLES.md](DELIVERABLES.md): Full architecture, system prompts, schema, 3-persona outputs, testing checklist, and roadmap
