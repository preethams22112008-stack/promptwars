"""Pydantic models and JSON Schema contracts for CleanAir Companion."""

from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field


LanguageCode = Literal["en", "hi"]
BudgetLevel = Literal["free", "low", "moderate"]
ConfidenceLevel = Literal["High", "Medium", "Low"]


class DailySchedule(BaseModel):
    morning_leave: str = Field(default="08:00", description="Typical morning departure HH:MM")
    school_run: bool = Field(default=False, description="Whether household has a school drop/pickup")
    evening_return: str = Field(default="18:30", description="Typical evening return HH:MM")
    outdoor_exercise_habit: Literal["none", "morning", "evening", "flexible"] = "morning"


class UserProfile(BaseModel):
    city: str = Field(..., min_length=1, max_length=100, description="City name, e.g. Delhi")
    neighborhood: Optional[str] = Field(default=None, max_length=100, description="Locality or neighborhood")
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    household_size: int = Field(default=3, ge=1, le=20)
    age_groups: List[Literal["infant_toddler", "school_child", "adult", "senior"]] = Field(
        default_factory=lambda: ["adult"]
    )
    health_conditions: List[
        Literal["none", "asthma", "copd", "heart_condition", "pregnancy", "allergies"]
    ] = Field(default_factory=lambda: ["none"])
    home_type: Literal["apartment", "independent_house", "shared_room_or_informal"] = "apartment"
    ventilation: Literal[
        "cross_ventilation", "single_side_windows", "exhaust_fan_only", "poor_or_sealed"
    ] = "single_side_windows"
    windows_sealing: Literal["well_sealed", "some_gaps", "drafty_or_unsealed"] = "some_gaps"
    kitchen_type: Literal[
        "enclosed_with_exhaust", "enclosed_no_exhaust", "open_or_semi_outdoor"
    ] = "enclosed_with_exhaust"
    commute_mode: Literal[
        "walking", "two_wheeler", "public_transit", "car", "work_from_home"
    ] = "public_transit"
    daily_schedule: DailySchedule = Field(default_factory=DailySchedule)
    budget_level: BudgetLevel = "low"
    cooking_fuel: Literal[
        "lpg_or_png", "electric_induction", "firewood_coal_biomass", "kerosene_or_mixed"
    ] = "lpg_or_png"
    language: LanguageCode = "en"
    consent_store_locally: bool = Field(
        default=True,
        description="User consent to keep profile only in local browser storage; server remains stateless.",
    )


class HourlyPoint(BaseModel):
    time: str
    pm25: float
    aqi: int


class AirQualityContext(BaseModel):
    city: str
    neighborhood: Optional[str] = None
    latitude: float
    longitude: float
    aqi: int = Field(..., ge=0, le=999)
    aqi_standard: str = "US EPA AQI (with WHO 2021 & India CPCB context)"
    aqi_band: Literal[
        "Good",
        "Moderate",
        "Unhealthy for Sensitive Groups",
        "Unhealthy",
        "Very Unhealthy",
        "Hazardous",
    ]
    aqi_band_local: str
    band_meaning: str
    color_token: Literal["good", "moderate", "usg", "unhealthy", "very_unhealthy", "hazardous"]
    main_pollutant: str
    pm25_ugm3: float
    pm10_ugm3: float
    who_pm25_ratio: float
    temperature_c: float
    humidity_pct: float
    wind_kmh: float
    wind_direction: str
    inversion_risk: Literal["Low", "Moderate", "High"]
    hourly_outlook: List[HourlyPoint] = Field(default_factory=list)
    source: str
    is_fallback: bool = False
    fallback_reason: Optional[str] = None
    fetched_at: str


class ImpactExplainer(BaseModel):
    what_it_does: str = Field(..., description="One-sentence mechanism explaining how it reduces harm")
    estimated_effect: str = Field(
        ..., description="Conservative range estimate, never fabricated precision"
    )
    confidence: ConfidenceLevel
    estimate_note: str = Field(
        default="Figures are research-based estimates and vary with home sealing, weather, and nearby sources."
    )
    who_benefits_most: str
    effort_and_cost: str
    source_citation: str


class RecommendationItem(BaseModel):
    id: str
    title: str
    action: str
    time_window: Optional[str] = None
    cost_tier: BudgetLevel
    category: Literal["routine", "commute", "mask", "indoor", "cooking", "swap", "community"]
    why_it_matters: ImpactExplainer


class AirSnapshotSummary(BaseModel):
    aqi: int
    aqi_band: str
    aqi_band_local: str
    main_pollutant: str
    pm25_ugm3: float
    pm10_ugm3: float
    weather_summary: str
    plain_language_meaning: str
    inversion_note: str


class TimelineActions(BaseModel):
    best_outdoor_window: str
    morning: List[RecommendationItem] = Field(..., min_length=1)
    daytime: List[RecommendationItem] = Field(..., min_length=1)
    evening: List[RecommendationItem] = Field(..., min_length=1)


class IndoorChecklist(BaseModel):
    free: List[RecommendationItem] = Field(..., min_length=1)
    low_cost: List[RecommendationItem] = Field(..., min_length=1)
    purchase: List[RecommendationItem] = Field(..., min_length=1)


class ImpactTodaySummary(BaseModel):
    summary: str
    estimated_exposure_reduction_range: str
    free_actions_count: int
    who_context_note: str
    encouragement_note: str


class DailyPlan(BaseModel):
    plan_id: str
    generated_at: str
    language: LanguageCode
    generation_mode: Literal["gemini_llm", "openai_llm", "grounded_fallback"]
    model_used: str
    air_snapshot: AirSnapshotSummary
    top_3_priorities: List[RecommendationItem] = Field(..., min_length=3, max_length=3)
    timeline: TimelineActions
    commute_and_mask_guidance: List[RecommendationItem] = Field(..., min_length=1)
    indoor_air_checklist: IndoorChecklist
    sustainable_swap_of_the_week: RecommendationItem
    your_impact_today: ImpactTodaySummary
    medical_safety_note: str
    sources_cited: List[str]


class PlanRequest(BaseModel):
    profile: UserProfile
    air_quality: Optional[AirQualityContext] = None


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=1000)
    profile: UserProfile
    air_quality: AirQualityContext
    latest_plan: Optional[DailyPlan] = None
    history: List[ChatTurn] = Field(default_factory=list, max_length=20)


class ChatResponse(BaseModel):
    answer: str
    action_tips: List[str] = Field(default_factory=list)
    why_it_matters: Optional[ImpactExplainer] = None
    medical_red_flag_triggered: bool = False
    confidence: ConfidenceLevel = "Medium"
    sources_cited: List[str] = Field(default_factory=list)
    generation_mode: Literal["gemini_llm", "openai_llm", "grounded_fallback"]


class CommunityActionItem(BaseModel):
    id: str
    title: str
    description: str
    audience: str
    effort_and_cost: str
    why_it_matters: ImpactExplainer


class CommunityKitResponse(BaseModel):
    city: str
    aqi: int
    aqi_band: str
    language: LanguageCode
    neighborhood_checklist: List[CommunityActionItem]
    school_advisory_template: str
    workplace_advisory_template: str
    whatsapp_share_summary: str


class WhatIfScenario(BaseModel):
    commute_choice: Literal[
        "unmasked_main_road",
        "side_lanes_and_n95",
        "enclosed_transit_or_carpool",
        "stay_indoors_wfh",
    ] = "side_lanes_and_n95"
    ventilation_choice: Literal[
        "open_all_day",
        "peak_sealed_afternoon_airing",
    ] = "peak_sealed_afternoon_airing"
    indoor_cleaner_choice: Literal[
        "none",
        "wet_mop_and_no_smoke",
        "diy_box_fan",
        "hepa_purifier",
    ] = "wet_mop_and_no_smoke"
    cooking_choice: Literal[
        "lpg_or_induction",
        "vented_or_outdoor_biomass",
        "indoor_biomass_unvented",
    ] = "lpg_or_induction"
    room_area_sqft: int = Field(default=180, ge=50, le=1500)
    ceiling_height_m: float = Field(default=2.7, ge=2.0, le=5.0)


class WhatIfRequest(BaseModel):
    profile: UserProfile
    air_quality: AirQualityContext
    scenario: WhatIfScenario


class CadrSizing(BaseModel):
    room_area_sqft: int
    room_volume_m3: float
    recommended_cadr_m3h: int
    recommended_cadr_cfm: int
    ach_target: str
    note: str


class WhatIfResponse(BaseModel):
    baseline_pm25_ugm3: float
    simulated_pm25_low: float
    simulated_pm25_high: float
    simulated_aqi_low: int
    simulated_aqi_high: int
    reduction_pct_low: int
    reduction_pct_high: int
    safe_ventilation_window: str
    cadr_sizing: CadrSizing
    summary: str
    why_it_matters: ImpactExplainer

