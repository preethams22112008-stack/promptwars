"""FastAPI entrypoint for CleanAir Companion."""

from __future__ import annotations

from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from backend.air_quality import fetch_live_air_quality
from backend.chat import generate_chat_reply
from backend.community import build_community_kit
from backend.config import settings
from backend.planner import generate_daily_plan
from backend.prompts import export_prompt_and_schema_bundle
from backend.schemas import (
    AirQualityContext,
    ChatRequest,
    ChatResponse,
    CommunityKitResponse,
    DailyPlan,
    LanguageCode,
    PlanRequest,
    WhatIfRequest,
    WhatIfResponse,
)
from backend.simulator import simulate_what_if

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app = FastAPI(
    title="CleanAir Companion API",
    description="GenAI environmental health companion for winter smog & urban air pollution.",
    version="1.0.0",
)

allowed_origins = [
    o.strip() for o in settings.cors_origins.split(",") if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self)"
    return response


@app.get("/api/health")
async def health_check() -> dict:
    llm_provider = (
        f"gemini:{settings.gemini_model}"
        if settings.gemini_api_key
        else (f"openai:{settings.openai_model}" if settings.openai_api_key else "grounded_fallback")
    )
    return {
        "status": "ok",
        "llm_mode": llm_provider,
        "aqi_provider": "waqi+open-meteo" if settings.waqi_token else "open-meteo (keyless)",
    }


@app.get("/api/air-quality", response_model=AirQualityContext)
async def get_air_quality(
    city: str = Query(default="Delhi", min_length=1, max_length=100),
    neighborhood: Optional[str] = Query(default=None),
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lon: Optional[float] = Query(default=None, ge=-180, le=180),
    lang: LanguageCode = Query(default="en"),
) -> AirQualityContext:
    return await fetch_live_air_quality(
        city=city,
        neighborhood=neighborhood,
        latitude=lat,
        longitude=lon,
        language=lang,
        waqi_token=settings.waqi_token,
    )


@app.post("/api/plan", response_model=DailyPlan)
async def create_daily_plan(req: PlanRequest) -> DailyPlan:
    aq = req.air_quality
    if aq is None:
        aq = await fetch_live_air_quality(
            city=req.profile.city,
            neighborhood=req.profile.neighborhood,
            latitude=req.profile.latitude,
            longitude=req.profile.longitude,
            language=req.profile.language,
            waqi_token=settings.waqi_token,
        )
    return await generate_daily_plan(req.profile, aq)


@app.post("/api/chat", response_model=ChatResponse)
async def chat_followup(req: ChatRequest) -> ChatResponse:
    return await generate_chat_reply(req)


@app.post("/api/community", response_model=CommunityKitResponse)
async def community_kit(
    aq: AirQualityContext,
    lang: LanguageCode = Query(default="en"),
) -> CommunityKitResponse:
    return build_community_kit(aq, lang)


@app.post("/api/simulate", response_model=WhatIfResponse)
async def simulate_scenario(req: WhatIfRequest) -> WhatIfResponse:
    return simulate_what_if(req)


@app.get("/api/schema")
async def get_prompts_and_schemas() -> dict:
    return export_prompt_and_schema_bundle()


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/sw.js")
    async def service_worker() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "sw.js", media_type="application/javascript")

    @app.get("/manifest.json")
    async def manifest() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "manifest.json", media_type="application/json")

    @app.get("/")
    async def index() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")
