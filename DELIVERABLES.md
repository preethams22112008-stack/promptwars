# CleanAir Companion — Complete Deliverables

This document summarizes all 5 project deliverables for **CleanAir Companion**, matching the implemented codebase in `cleanair-companion/`.

---

## 1. Architecture Overview & Data Flow

CleanAir Companion is a mobile-first, offline-capable Progressive Web App (PWA) powered by a **React 18 + Tailwind CSS** frontend and a lightweight **FastAPI + Pydantic** backend.

```mermaid
flowchart TD
    U[User Mobile / Desktop Browser] -->|1. Onboarding Profile + Consent| UI[React + Tailwind PWA]
    UI -->|Save locally if consented| LS[(Browser localStorage + Service Worker sw.js)]
    UI -->|2. GET /api/air-quality| API[FastAPI Backend]
    API -->|Geocode & Current/Hourly PM2.5, PM10, Weather, Wind| OM[Open-Meteo Air Quality & Weather APIs]
    API -->|Optional Station Override| WAQI[WAQI API if WAQI_TOKEN set]
    OM -->|On timeout/error| FB[Safe Winter Smog Fallback Context]
    UI -->|3. POST /api/plan| API
    API -->|Profile + Live AQI + Schema| LLM{Gemini / OpenAI JSON Mode}
    LLM -->|Validates against DailyPlan Pydantic Schema| API
    LLM -->|Unset or invalid JSON| GE[Grounded Evidence Engine v1]
    API -->|Validated DailyPlan JSON| UI
    UI -->|4. POST /api/chat| API
    API -->|Red-Flag Precheck + Profile + AQI| CHAT[Chat Generator / Guardrail]
    UI -->|5. POST /api/community| COMM[RWA & School Advisory Kit]
```

### Privacy & Low-Bandwidth Design
- **Stateless Server**: Household health conditions (`asthma`, `copd`, `heart_condition`, `pregnancy`) and age groups are **never stored in a server database**. By default (and only when `consent_store_locally` is checked), profiles and the latest `DailyPlan` stay in browser `localStorage` + `sw.js` cache.
- **Offline Continuity**: `frontend/sw.js` caches the app shell; `localStorage` serves the last saved AQI snapshot, daily plan, and indoor checklist automatically when offline.
- **Accessibility**: High-contrast, color-blind-safe AQI cards encode risk via **shape icons + border patterns + plain-language bands** (not color alone) and `min-height: 44px` touch targets.

---

## 2. System Prompts & JSON Schema

The full prompts and auto-generated JSON schemas are exported at runtime via `GET /api/schema` and saved in [deliverables/prompts_and_schemas.json](deliverables/prompts_and_schemas.json).

### Daily Plan System Prompt (`DAILY_PLAN_SYSTEM_PROMPT` in [backend/prompts.py](backend/prompts.py))
- Grounds all advice in **WHO 2021 AQG (PM2.5 24h = 15 µg/m³)**, **US EPA / India CPCB AQI bands**, **ASHRAE / Harvard Healthy Buildings**, and **NIOSH / BIS N95 & FFP2 standards**.
- Strictly forbids fabricated statistics: requires conservative range estimates (`25–45%`), honest `confidence` labels (`High` / `Medium` / `Low`), and explicit uncertainty notes.
- Prohibits medical diagnosis and enforces red-flag emergency guidance.
- Enforces **free actions first**, cultural/economic sensitivity (no assumption of HEPA/EV affordability; plants framed honestly as a minor `<1–5%` aid, not a smog fix), Grade 8 readability, and bilingual output (`en` / `hi`).
- Requires a complete `why_it_matters` (`ImpactExplainer`) object on **every single recommendation**.

### Structured Output Schema (`DailyPlan` in [backend/schemas.py](backend/schemas.py))
Top-level fields validated strictly by Pydantic on every LLM or fallback response:
- `plan_id`, `generated_at`, `language`, `generation_mode`, `model_used`
- `air_snapshot`: `aqi`, `aqi_band`, `aqi_band_local`, `main_pollutant`, `pm25_ugm3`, `pm10_ugm3`, `weather_summary`, `plain_language_meaning`, `inversion_note`
- `top_3_priorities`: exactly 3 `RecommendationItem` objects (always includes ≥1 `free` option)
- `timeline`: `best_outdoor_window`, `morning[]`, `daytime[]`, `evening[]`
- `commute_and_mask_guidance`: route alternatives + N95/FFP2 nose-bridge fit steps
- `indoor_air_checklist`: ranked tiers `free[]`, `low_cost[]`, `purchase[]`
- `sustainable_swap_of_the_week`: single high-impact household/neighborhood swap
- `your_impact_today`: summary, conservative exposure reduction range, free action count, WHO context note, encouragement note
- `medical_safety_note` & `sources_cited`

Every `RecommendationItem` enforces:
```json
{
  "why_it_matters": {
    "what_it_does": "One-sentence physical/biological mechanism",
    "estimated_effect": "Conservative range estimate (e.g., 25–45%)",
    "confidence": "High | Medium | Low",
    "estimate_note": "Figures are research-based estimates and vary with home sealing, weather, and nearby sources.",
    "who_benefits_most": "Children, older adults, asthma/COPD, etc.",
    "effort_and_cost": "Time + ₹/$ cost",
    "source_citation": "WHO 2021 AQG / EPA / CPCB / ASHRAE / NIOSH"
  }
}
```

---

## 3. Working Code for Core Flow

1. **Onboarding (`OnboardingForm` in [frontend/app.js](frontend/app.js))**: <2-minute setup with city presets/GPS detect, household ages & health sensitivities, home sealing/ventilation/kitchen, commute & schedule, budget (`free`/`low`/`moderate`), cooking fuel, language (`en`/`hi`), and explicit local-only privacy consent.
2. **Live AQI + Weather + Safe Fallback ([backend/air_quality.py](backend/air_quality.py))**: Fetches Open-Meteo Air Quality (PM2.5, PM10, US AQI, hourly outlook) and Weather (temp, humidity, wind, inversion risk) with optional WAQI station override and automatic conservative winter-smog fallback if APIs fail.
3. **Personalized Plan ([backend/planner.py](backend/planner.py))**: Invokes Gemini or OpenAI JSON mode if configured, validates against `DailyPlan`, and falls back seamlessly to `build_grounded_plan`.
4. **Conversational Chat ([backend/chat.py](backend/chat.py))**: Grounds follow-ups in profile + live AQI, triggers immediate emergency warnings on acute symptoms via `detect_medical_red_flag`, and returns structured `ChatResponse` with `why_it_matters`.
5. **Community Mode ([backend/community.py](backend/community.py))**: RWA/neighborhood checklist, collective impact tracker, and auto-filled School, Workplace, and WhatsApp advisories.

---

## 4. Sample Outputs for 3 Personas

Full verified JSON payloads generated directly by our backend are stored in [deliverables/sample_outputs.json](deliverables/sample_outputs.json). Highlights from the 3 personas:

### Persona 1: Family with an Asthmatic Child (Rohini, Delhi — 4 members, low budget, public transit, school run)
- **Air Snapshot**: AQI `285` (`Very Unhealthy` / CPCB `Very Poor`), PM2.5 `148.2 µg/m³` (`9.9×` WHO 24h guideline), `High` inversion risk.
- **Top 3 Priorities**:
  1. Keep school-age kids & asthmatic member indoors during peaks and keep prescribed rescue inhaler accessible (*Free*, est. `30–55%` lower personal PM2.5 dose, Confidence: *High*).
  2. Close street-facing windows `06:00–10:30` & after `17:30`, tucking damp cloths along gaps (*Free*, est. `25–45%` lower indoor PM2.5, Confidence: *Medium*).
  3. Snug N95/FFP2 mask with 2-hand nose bridge pinch (`~₹50–₹120`, filters `90–95%+` PM2.5 when fitted, Confidence: *High*).
- **Follow-up Chat** (*"Is it safe for my 5-year-old with asthma to cycle outside today?"*): Advises against outdoor cycling at AQI `285` (`9.9×` WHO guideline), explains increased breathing volume multiplies dose, suggests indoor movement games, and notes N95 masks are not for heavy cycling or children under 2.

### Persona 2: Elderly Couple in an Apartment (Sector 62, Noida — 2 seniors, COPD + heart condition, moderate budget, WFH)
- **Air Snapshot**: AQI `270` (`Very Unhealthy` / CPCB `Very Poor`), PM2.5 `140.4 µg/m³` (`9.4×` WHO guideline).
- **Top 3 Priorities**:
  1. Shelter seniors with COPD/heart conditions during morning/evening smog peaks and keep cardiac/lung prescriptions ready (*Free*).
  2. Seal windows during `06:00–10:30` & `17:30+`, opening briefly for 15–20 min at `13:30–15:30` to flush indoor CO2 (*Free*).
  3. Batch pharmacy/grocery errands into the `13:00–16:00` midday dip (*Free*, est. `15–35%` lower outdoor exposure vs rush hour).
- **Indoor Purchase Option**: Explains CADR sizing (`~250–350 m³/h` True HEPA H13 for a `180–280 sq ft` bedroom, avoiding ozone/ionizers) while still prioritizing free sealing and wet mopping first.

### Persona 3: Low-Income Household Using Firewood/Coal (Alambagh, Lucknow — 6 members incl. infant, senior, pregnant member, free budget, enclosed kitchen without exhaust)
- **Air Snapshot**: AQI `235` (`Very Unhealthy`), PM2.5 `122.2 µg/m³` (`8.1×` WHO guideline).
- **Top 3 Priorities** (zero-cost dignity & cultural sensitivity):
  1. Protect infant, pregnant member, children, and seniors from peak smog indoors (*Free*).
  2. Cook in the airiest open doorway/courtyard facing outward wind, cover pots with lids, use dry split wood (never plastic/trash), and keep kids away from stove smoke (*Free*, est. `40–70%` lower bedroom smoke exposure, Confidence: *High*).
  3. Fit-checked N95/FFP2 for two-wheeler commute (`~₹50–₹120`, reusable 5–7 days).
- **Sustainable Swap of the Week**: Sort out plastic/painted wood/damp leaves from fires and explore clean-cooking / Ujjwala LPG subsidies (`50–85%` indoor smoke cut).
- **Plants Reality Check**: Explicitly clarifies potted plants remove `<1–5%` of airborne PM2.5—comforting greenery, **not a smog fix**.

---

## 5. Testing Checklist & Future Improvements

### Verification & Testing Checklist
- [x] `GET /api/health` and all frontend PWA static routes (`/`, `/static/app.js`, `/sw.js`, `/manifest.json`) return `200 OK`.
- [x] EPA PM2.5 AQI breakpoints accurately map Good → Hazardous bands.
- [x] Upstream network failure on `/api/air-quality` returns a safe conservative winter-smog fallback (`is_fallback: true`).
- [x] `/api/plan` passes strict `DailyPlan` schema validation across all 3 personas in both English (`en`) and Hindi (`hi`).
- [x] Every recommendation item across priorities, timeline, commute, indoor checklist, and swap includes complete `why_it_matters` fields + at least one `free` option.
- [x] `/api/chat` grounds responses in profile + live AQI and triggers `medical_red_flag_triggered: true` on chest pain / severe breathlessness without diagnosing.
- [x] `/api/community` auto-populates School, Workplace, and WhatsApp templates with live AQI.

### Future Improvements
1. **Hyperlocal Sensor Fusion**: Integrate CPCB continuous station feeds and low-cost purple-air/community PM2.5 nodes for street-level interpolation.
2. **Proactive Smog Alerts**: Web Push notifications when hourly inversion forecasts cross AQI 200 or when a clean afternoon airing window opens.
3. **Additional Regional Languages & Audio Readouts**: Add Bengali, Marathi, Tamil, Punjabi, and Urdu plus low-bandwidth Web Speech TTS for elderly or low-literacy users.
4. **Offline Pre-bundled Tailwind Build**: Add an optional Vite/Tailwind build step for production deployments to eliminate the initial CDN fetch on first load.
