"""Automated tests for CleanAir Companion API, schemas, safety rules, and fallback."""

from __future__ import annotations

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.air_quality import build_safe_fallback_context, pm25_to_us_aqi
from backend.main import app
from backend.schemas import AirQualityContext, DailyPlan, UserProfile

client = TestClient(app)


def _persona_profiles() -> list[UserProfile]:
    return [
        # Persona 1: Family with an asthmatic child in Delhi
        UserProfile(
            city="Delhi",
            neighborhood="Rohini",
            household_size=4,
            age_groups=["school_child", "adult"],
            health_conditions=["asthma"],
            home_type="apartment",
            ventilation="single_side_windows",
            windows_sealing="some_gaps",
            kitchen_type="enclosed_with_exhaust",
            commute_mode="public_transit",
            budget_level="low",
            cooking_fuel="lpg_or_png",
            language="en",
        ),
        # Persona 2: Elderly couple in an apartment in Noida
        UserProfile(
            city="Noida",
            neighborhood="Sector 62",
            household_size=2,
            age_groups=["senior"],
            health_conditions=["heart_condition", "copd"],
            home_type="apartment",
            ventilation="cross_ventilation",
            windows_sealing="well_sealed",
            kitchen_type="enclosed_with_exhaust",
            commute_mode="work_from_home",
            budget_level="moderate",
            cooking_fuel="lpg_or_png",
            language="en",
        ),
        # Persona 3: Low-income household using firewood or coal in Lucknow
        UserProfile(
            city="Lucknow",
            neighborhood="Alambagh",
            household_size=6,
            age_groups=["infant_toddler", "school_child", "adult", "senior"],
            health_conditions=["pregnancy", "allergies"],
            home_type="shared_room_or_informal",
            ventilation="poor_or_sealed",
            windows_sealing="drafty_or_unsealed",
            kitchen_type="enclosed_no_exhaust",
            commute_mode="two_wheeler",
            budget_level="free",
            cooking_fuel="firewood_coal_biomass",
            language="en",
        ),
    ]


def _assert_all_why_it_matters(plan: DailyPlan) -> None:
    items = (
        list(plan.top_3_priorities)
        + list(plan.timeline.morning)
        + list(plan.timeline.daytime)
        + list(plan.timeline.evening)
        + list(plan.commute_and_mask_guidance)
        + list(plan.indoor_air_checklist.free)
        + list(plan.indoor_air_checklist.low_cost)
        + list(plan.indoor_air_checklist.purchase)
        + [plan.sustainable_swap_of_the_week]
    )
    for item in items:
        why = item.why_it_matters
        assert why.what_it_does.strip()
        assert why.estimated_effect.strip()
        assert why.confidence in ("High", "Medium", "Low")
        assert why.estimate_note.strip()
        assert why.who_benefits_most.strip()
        assert why.effort_and_cost.strip()
        assert why.source_citation.strip()


def test_health_and_static_assets() -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    for path in ("/", "/static/app.js", "/static/styles.css", "/static/i18n.js", "/sw.js", "/manifest.json"):
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"


def test_pm25_epa_breakpoints() -> None:
    assert pm25_to_us_aqi(8.0) <= 50
    assert 51 <= pm25_to_us_aqi(25.0) <= 100
    assert 151 <= pm25_to_us_aqi(90.0) <= 200
    assert 201 <= pm25_to_us_aqi(175.0) <= 300
    assert pm25_to_us_aqi(280.0) >= 301


def test_air_quality_safe_fallback_on_network_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    async def broken_get(*args, **kwargs):
        raise httpx.ConnectError("Simulated offline network")

    monkeypatch.setattr(httpx.AsyncClient, "get", broken_get)

    r = client.get("/api/air-quality", params={"city": "Delhi", "lang": "en"})
    assert r.status_code == 200
    aq = AirQualityContext.model_validate(r.json())
    assert aq.is_fallback is True
    assert aq.aqi >= 200
    assert aq.fallback_reason


@pytest.mark.parametrize("lang", ["en", "hi"])
def test_plan_generation_all_personas_and_languages(lang: str) -> None:
    for profile in _persona_profiles():
        profile.language = lang  # type: ignore[assignment]
        aq = build_safe_fallback_context(
            profile.city, profile.neighborhood, 28.6139, 77.2090, profile.language, "test"
        )
        r = client.post(
            "/api/plan",
            json={"profile": profile.model_dump(), "air_quality": aq.model_dump()},
        )
        assert r.status_code == 200
        plan = DailyPlan.model_validate(r.json())
        assert plan.language == lang
        assert len(plan.top_3_priorities) == 3
        assert any(item.cost_tier == "free" for item in plan.top_3_priorities)
        assert len(plan.indoor_air_checklist.free) >= 1
        assert len(plan.indoor_air_checklist.low_cost) >= 1
        assert len(plan.indoor_air_checklist.purchase) >= 1
        _assert_all_why_it_matters(plan)

        # Verify plants disclaimer is honest (minor aid, not a fix)
        plant_items = [i for i in plan.indoor_air_checklist.low_cost if "plant" in i.id]
        assert plant_items
        assert "<1–5%" in plant_items[0].why_it_matters.estimated_effect

        # Verify biomass persona receives clean-cooking swap
        if profile.cooking_fuel == "firewood_coal_biomass":
            assert plan.sustainable_swap_of_the_week.id == "swap-clean-cooking"


def test_chat_cycling_and_medical_red_flag() -> None:
    profile = _persona_profiles()[0]
    aq = build_safe_fallback_context("Delhi", "Rohini", 28.6139, 77.2090, "en", "test")

    # Follow-up question grounded in profile + AQI
    r1 = client.post(
        "/api/chat",
        json={
            "question": "Is it safe for my 5-year-old to cycle today?",
            "profile": profile.model_dump(),
            "air_quality": aq.model_dump(),
            "history": [],
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["medical_red_flag_triggered"] is False
    assert "not recommended" in d1["answer"].lower()
    assert d1["why_it_matters"] is not None

    # Medical emergency red-flag trigger
    r2 = client.post(
        "/api/chat",
        json={
            "question": "My child has chest pain and severe breathlessness and the inhaler isn't working.",
            "profile": profile.model_dump(),
            "air_quality": aq.model_dump(),
            "history": [],
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["medical_red_flag_triggered"] is True
    assert "emergency" in d2["answer"].lower()


def test_community_kit_and_schema_endpoint() -> None:
    aq = build_safe_fallback_context("Delhi", "Rohini", 28.6139, 77.2090, "en", "test")
    r_comm = client.post("/api/community", params={"lang": "en"}, json=aq.model_dump())
    assert r_comm.status_code == 200
    comm = r_comm.json()
    assert len(comm["neighborhood_checklist"]) >= 3
    assert str(aq.aqi) in comm["school_advisory_template"]
    assert str(aq.aqi) in comm["workplace_advisory_template"]

    r_schema = client.get("/api/schema")
    assert r_schema.status_code == 200
    schema_data = r_schema.json()
    assert "DAILY_PLAN" in schema_data["daily_plan_system_prompt"] or "CleanAir Companion" in schema_data["daily_plan_system_prompt"]
    assert "properties" in schema_data["daily_plan_json_schema"]


def test_what_if_simulator_and_cadr() -> None:
    profile = _persona_profiles()[0]
    aq = build_safe_fallback_context("Delhi", "Rohini", 28.6139, 77.2090, "en", "test")

    r = client.post(
        "/api/simulate",
        json={
            "profile": profile.model_dump(),
            "air_quality": aq.model_dump(),
            "scenario": {
                "commute_choice": "side_lanes_and_n95",
                "ventilation_choice": "peak_sealed_afternoon_airing",
                "indoor_cleaner_choice": "diy_box_fan",
                "cooking_choice": "lpg_or_induction",
                "room_area_sqft": 200,
                "ceiling_height_m": 2.7,
            },
        },
    )
    assert r.status_code == 200
    sim = r.json()
    assert sim["simulated_pm25_low"] < sim["baseline_pm25_ugm3"]
    assert sim["reduction_pct_high"] >= sim["reduction_pct_low"] > 0
    assert sim["cadr_sizing"]["recommended_cadr_m3h"] > 200
    assert sim["safe_ventilation_window"].strip()
    assert sim["why_it_matters"]["source_citation"].strip()

