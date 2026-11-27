"""Generate verified sample outputs for the 3 personas and export prompt/schema JSON."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.air_quality import build_safe_fallback_context, fetch_live_air_quality
from backend.chat import generate_chat_reply
from backend.planner import build_grounded_plan
from backend.prompts import export_prompt_and_schema_bundle
from backend.schemas import ChatRequest, DailySchedule, UserProfile


PERSONAS = [
    (
        "Persona 1: Family with an asthmatic child (Delhi)",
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
            daily_schedule=DailySchedule(
                morning_leave="07:30",
                school_run=True,
                evening_return="18:30",
                outdoor_exercise_habit="morning",
            ),
            budget_level="low",
            cooking_fuel="lpg_or_png",
            language="en",
        ),
        "Is it safe for my 5-year-old with asthma to cycle outside today?",
    ),
    (
        "Persona 2: Elderly couple in an apartment (Noida)",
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
            daily_schedule=DailySchedule(
                morning_leave="09:30",
                school_run=False,
                evening_return="17:00",
                outdoor_exercise_habit="morning",
            ),
            budget_level="moderate",
            cooking_fuel="lpg_or_png",
            language="en",
        ),
        "When can we open our apartment windows for fresh air today?",
    ),
    (
        "Persona 3: Low-income household using firewood or coal (Lucknow)",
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
            daily_schedule=DailySchedule(
                morning_leave="07:00",
                school_run=True,
                evening_return="20:00",
                outdoor_exercise_habit="none",
            ),
            budget_level="free",
            cooking_fuel="firewood_coal_biomass",
            language="en",
        ),
        "Do indoor houseplants clean cooking smoke and smog, or what free step works better?",
    ),
]


async def main() -> None:
    out_dir = ROOT / "deliverables"
    out_dir.mkdir(exist_ok=True)

    bundle = export_prompt_and_schema_bundle()
    (out_dir / "prompts_and_schemas.json").write_text(
        json.dumps(bundle, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    persona_results = []
    for title, profile, sample_q in PERSONAS:
        try:
            aq = await fetch_live_air_quality(
                profile.city, profile.neighborhood, language=profile.language
            )
        except Exception:
            aq = build_safe_fallback_context(
                profile.city, profile.neighborhood, 28.6139, 77.2090, profile.language, "offline"
            )
        plan = build_grounded_plan(profile, aq)
        chat_res = await generate_chat_reply(
            ChatRequest(
                question=sample_q,
                profile=profile,
                air_quality=aq,
                latest_plan=plan,
                history=[],
            )
        )
        persona_results.append(
            {
                "persona_title": title,
                "profile": profile.model_dump(),
                "air_quality": aq.model_dump(),
                "daily_plan": plan.model_dump(),
                "sample_chat_question": sample_q,
                "sample_chat_response": chat_res.model_dump(),
            }
        )

    (out_dir / "sample_outputs.json").write_text(
        json.dumps(persona_results, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"Wrote {len(persona_results)} persona outputs to {out_dir}")


if __name__ == "__main__":
    asyncio.run(main())
