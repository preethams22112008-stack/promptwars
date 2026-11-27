"""Unit tests covering air quality calculations, simulator math, security headers, and LLM fallback."""

from __future__ import annotations

import asyncio
from fastapi.testclient import TestClient
import httpx
import pytest

from backend.air_quality import (
    build_safe_fallback_context,
    classify_aqi_band,
    compute_inversion_risk,
    degrees_to_cardinal,
    fetch_live_air_quality,
    pm10_to_us_aqi,
)
from backend.chat import generate_chat_reply
from backend.config import settings
from backend.llm_client import call_gemini_json, strip_json_fences
from backend.main import app
from backend.planner import generate_daily_plan
from backend.schemas import ChatRequest, UserProfile, WhatIfRequest, WhatIfScenario
from backend.simulator import compute_cadr_sizing, derive_safe_ventilation_window, simulate_what_if

client = TestClient(app)


def test_security_headers_and_modular_static_files() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"
    assert resp.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"
    assert resp.headers.get("Permissions-Policy") == "geolocation=(self)"

    for comp in (
        "/static/engine.js",
        "/static/components/ui.js",
        "/static/components/OnboardingForm.js",
        "/static/components/DailyPlanView.js",
        "/static/components/WhatIfSimulatorView.js",
        "/static/components/ChatView.js",
        "/static/components/CommunityView.js",
    ):
        assert client.get(comp).status_code == 200


def test_air_quality_helpers_and_bands() -> None:
    assert pm10_to_us_aqi(40) <= 50
    assert 101 <= pm10_to_us_aqi(200) <= 150
    assert degrees_to_cardinal(None) == "Calm"
    assert degrees_to_cardinal(0) == "N"
    assert degrees_to_cardinal(315) == "NW"
    assert compute_inversion_risk(12.0, 5.0, 75.0) == "High"
    assert compute_inversion_risk(28.0, 18.0, 40.0) == "Low"

    for score in (25, 75, 125, 175, 250, 350):
        en = classify_aqi_band(score, "en")
        hi = classify_aqi_band(score, "hi")
        assert en[0] and en[2] and en[3]
        assert hi[1] and hi[3]


def test_cadr_sizing_and_biomass_simulator_warning() -> None:
    cadr = compute_cadr_sizing(200, 2.7, "en")
    assert cadr.room_volume_m3 == 50.2
    assert cadr.recommended_cadr_m3h == 226
    assert cadr.recommended_cadr_cfm == 133

    aq = build_safe_fallback_context("Lucknow", "Alambagh", 26.85, 80.95, "en", "test")
    assert "14:00" in derive_safe_ventilation_window(aq, "en")

    profile = UserProfile(city="Lucknow", cooking_fuel="firewood_coal_biomass", budget_level="free")
    res = simulate_what_if(
        WhatIfRequest(
            profile=profile,
            air_quality=aq,
            scenario=WhatIfScenario(
                commute_choice="unmasked_main_road",
                ventilation_choice="open_all_day",
                indoor_cleaner_choice="none",
                cooking_choice="indoor_biomass_unvented",
            ),
        )
    )
    assert res.simulated_pm25_low > res.baseline_pm25_ugm3
    assert "warning" in res.summary.lower()


def test_strip_json_fences_and_gemini_header_auth(monkeypatch: pytest.MonkeyPatch) -> None:
    fenced = '```json\n{"ok": true}\n```'
    assert strip_json_fences(fenced) == '{"ok": true}'

    captured_headers = {}

    class DummyResp:
        status_code = 200

        def json(self) -> dict:
            return {"candidates": [{"content": {"parts": [{"text": '{"invalid": "schema"}'}]}}]}

    async def mock_post(self, url, headers=None, json=None, **kwargs):
        captured_headers.update(headers or {})
        return DummyResp()

    monkeypatch.setattr(settings, "gemini_api_key", "dummy-test-key")
    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    raw, model = asyncio.run(call_gemini_json("sys", "user"))
    assert raw == '{"invalid": "schema"}'
    assert model == settings.gemini_model
    assert captured_headers.get("x-goog-api-key") == "dummy-test-key"

    # Malformed LLM schema falls back safely to grounded_fallback
    aq = build_safe_fallback_context("Delhi", None, 28.6, 77.2, "en", "test")
    plan = asyncio.run(generate_daily_plan(UserProfile(city="Delhi"), aq))
    assert plan.generation_mode == "grounded_fallback"


def test_chat_hindi_red_flag_and_topics(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "openai_api_key", "")
    aq_hi = build_safe_fallback_context("Delhi", None, 28.6, 77.2, "hi", "test")
    p_hi = UserProfile(city="Delhi", language="hi")

    red = asyncio.run(
        generate_chat_reply(
            ChatRequest(question="मेरे पिताजी को सीने में दर्द और सांस नहीं आ रही है", profile=p_hi, air_quality=aq_hi)
        )
    )
    assert red.medical_red_flag_triggered is True
    assert "112" in red.answer

    aq_en = build_safe_fallback_context("Delhi", None, 28.6, 77.2, "en", "test")
    p_en = UserProfile(city="Delhi", language="en")
    mask_reply = asyncio.run(
        generate_chat_reply(ChatRequest(question="Should I wear a cloth mask or N95?", profile=p_en, air_quality=aq_en))
    )
    assert "n95" in mask_reply.answer.lower()
    assert mask_reply.medical_red_flag_triggered is False


def test_mocked_live_open_meteo_response(monkeypatch: pytest.MonkeyPatch) -> None:
    class DummyResp:
        def __init__(self, payload: dict) -> None:
            self.status_code = 200
            self._payload = payload

        def json(self) -> dict:
            return self._payload

    async def mock_get(self, url, params=None, **kwargs):
        if "geocoding-api" in url:
            return DummyResp({"results": [{"name": "Delhi", "latitude": 28.61, "longitude": 77.21}]})
        if "air-quality-api" in url:
            return DummyResp(
                {
                    "current": {"pm2_5": 95.0, "pm10": 160.0, "us_aqi": 175},
                    "hourly": {
                        "time": [f"2026-11-27T{h:02d}:00" for h in range(24)],
                        "pm2_5": [90.0] * 24,
                        "us_aqi": [170] * 24,
                    },
                }
            )
        return DummyResp(
            {"current": {"temperature_2m": 15.0, "relative_humidity_2m": 65.0, "wind_speed_10m": 6.0, "wind_direction_10m": 315}}
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", mock_get)
    aq = asyncio.run(fetch_live_air_quality("Delhi", language="en"))
    assert aq.is_fallback is False
    assert aq.aqi >= 175
    assert aq.wind_direction == "NW"
    assert len(aq.hourly_outlook) == 6
