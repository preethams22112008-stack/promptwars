# Building CleanAir Companion: Turning Raw AQI Numbers into Everyday Household Action

*Submission Technical Blog — Challenge 6: Urban Air Quality Assistant (PromptWars Virtual)*

---

## 1. The Problem: Why Raw AQI Numbers Aren't Enough

Every winter across South Asian and global urban centers, millions of families open weather apps only to see a single alarming number—**AQI 285**—without knowing what it means for *their* 5-year-old's asthma, *their* morning school run, *when* it is safe to crack a window, or what they can do on a **₹0 budget**.

Most air-quality apps stop at displaying raw indexes. **CleanAir Companion** bridges that gap by combining:
1. **Diurnal & meteorological context** (PM2.5, PM10, wind speed, temperature inversion risk, and hourly curves from **Open-Meteo Air Quality & Weather** plus optional **WAQI** station feeds).
2. **A <2-minute household profile** (ages, asthma/COPD/heart/pregnancy sensitivities, home sealing, kitchen exhaust, cooking fuel, commute mode, and budget tier).
3. **Structured GenAI synthesis** that outputs a calm, Grade-8-readable daily plan—complete with an expandable **"Why this matters"** impact card on every recommendation, a **What-If Exposure Simulator**, an **IAQ CADR Purifier Sizing Coach**, bilingual **English & Hindi** support, **Community RWA/School templates**, and **offline PWA access**.

---

## 2. Prompt Strategy & Structured Guardrails

To make GenAI safe and reliable for environmental health communication, we enforce a strict **system prompt + Pydantic JSON schema contract** ([prompts.py](backend/prompts.py), [schemas.py](backend/schemas.py)):

* **No Invented Statistics:** The prompt forbids fabricated exact numbers. Every `why_it_matters` object (`ImpactExplainer`) requires a conservative range (e.g., `25–45%`), an explicit `confidence` label (`High` / `Medium` / `Low`), an estimate disclaimer, and brief credible citations (**WHO 2021 AQG**, **US EPA / India CPCB**, **ASHRAE / Harvard Healthy Buildings**, **NIOSH / BIS N95**).
* **Free Options First & Economic Dignity:** Every household receives actionable zero-cost options (timed window sealing during morning/evening inversions, wet mopping instead of dry sweeping, open-doorway biomass cooking with dry wood) without assuming HEPA purifier or EV affordability. Houseplants are honestly framed as a `<1–5%` minor comfort aid rather than a smog fix.
* **Medical Red-Flag Safety:** A deterministic pre- and post-check (`detect_medical_red_flag` in [prompts.py](backend/prompts.py)) immediately surfaces emergency medical care guidance if a user mentions chest pain, severe breathlessness, bluish lips, or an unresponsive inhaler—while strictly avoiding medical diagnosis.

---

## 3. Architecture Overview

```text
[React 18 + Tailwind PWA + sw.js]
        │
        ├── GET  /api/air-quality  ──▶ Open-Meteo AQ & Weather (+ optional WAQI) ──▶ Safe Fallback
        ├── POST /api/plan         ──▶ Gemini / OpenAI JSON Mode ──▶ Pydantic DailyPlan ──▶ Grounded Engine
        ├── POST /api/simulate     ──▶ What-If Exposure Range + Diurnal Ventilation + CADR Calculator
        ├── POST /api/chat         ──▶ Red-Flag Guardrail + Profile/AQI-Grounded Q&A
        └── POST /api/community    ──▶ RWA Checklist + School/Workplace/WhatsApp Templates
```

* **Privacy by Design:** Sensitive health details stay in browser `localStorage` (only when the user checks consent) and are processed statelessly per request—never persisted on a server database.
* **Offline Resilience:** Service Worker caching (`sw.js`) and `localStorage` ensure families on low-bandwidth phones can still access their last saved plan even without internet.

---

## 4. Key Takeaways

By pairing live diurnal meteorology with structured, schema-validated GenAI and an interactive **What-If & CADR Coach**, CleanAir Companion turns intimidating pollution data into calm, practical, dignified protection for every household.
