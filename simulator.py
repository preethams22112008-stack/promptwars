"""Interactive What-If Exposure Simulator, Safe Ventilation Window & CADR IAQ Coach."""

from __future__ import annotations

from backend.air_quality import pm25_to_us_aqi
from backend.schemas import (
    AirQualityContext,
    CadrSizing,
    ImpactExplainer,
    LanguageCode,
    WhatIfRequest,
    WhatIfResponse,
)


def compute_cadr_sizing(
    room_area_sqft: int,
    ceiling_height_m: float,
    lang: LanguageCode,
) -> CadrSizing:
    """Compute recommended HEPA CADR for 4-5 Air Changes per Hour (AHAM/EPA standard)."""
    area_m2 = room_area_sqft * 0.092903
    volume_m3 = round(area_m2 * ceiling_height_m, 1)
    # 4.5 ACH sits squarely in EPA/AHAM 4-5 ACH guidance for wildfire/smog episodes
    cadr_m3h = round(volume_m3 * 4.5)
    cadr_cfm = round(cadr_m3h / 1.699)
    note = (
        f"{room_area_sqft} वर्ग फुट के बंद कमरे (4–5 ACH) के लिए कम से कम ~{cadr_m3h} m³/h ({cadr_cfm} CFM) CADR वाला True HEPA चुनें; ओज़ोन/ऑयनाइज़र से बचें।"
        if lang == "hi"
        else f"For a closed {room_area_sqft} sq ft room (4–5 air changes/hr), look for ≥{cadr_m3h} m³/h (~{cadr_cfm} CFM) CADR with True HEPA (no ionizer/ozone)."
    )
    return CadrSizing(
        room_area_sqft=room_area_sqft,
        room_volume_m3=volume_m3,
        recommended_cadr_m3h=cadr_m3h,
        recommended_cadr_cfm=cadr_cfm,
        ach_target="4–5 ACH",
        note=note,
    )


def derive_safe_ventilation_window(aq: AirQualityContext, lang: LanguageCode) -> str:
    """Pick the safest window-opening period from diurnal hourly outlook."""
    hi = lang == "hi"
    if aq.hourly_outlook:
        best = min(aq.hourly_outlook, key=lambda p: p.pm25)
        if aq.aqi > 250:
            return (
                f"बाहरी हवा बहुत खराब है; केवल बहुत जरूरी होने पर {best.time} के आसपास 10–15 मिनट (AQI ~{best.aqi}) के लिए ही खिड़की खोलें।"
                if hi
                else f"Ambient smog is severe: limit airing to 10–15 min around {best.time} (lowest dip ~AQI {best.aqi}) solely to clear indoor CO2/cooking steam."
            )
        if aq.aqi > 120:
            return (
                f"दोपहर {best.time}–16:00 के बीच 15–20 मिनट क्रॉस-वेंटिलेशन सबसे सुरक्षित है (AQI ~{best.aqi}); सुबह 06:00–10:30 और शाम 17:30+ बंद रखें।"
                if hi
                else f"Best airing window: 15–20 min around {best.time}–16:00 (~AQI {best.aqi}); keep outer windows sealed 06:00–10:30 and after 17:30."
            )
    return (
        "10:30–16:30 के बीच ताज़ा हवा के लिए खिड़कियाँ खोलना सामान्यतः सुरक्षित है।"
        if hi
        else "10:30–16:30 is generally safe for steady cross-ventilation today."
    )


def simulate_what_if(req: WhatIfRequest) -> WhatIfResponse:
    """Simulate conservative household PM2.5 exposure range under chosen scenario."""
    aq = req.air_quality
    s = req.scenario
    lang = req.profile.language
    hi = lang == "hi"

    # Unmitigated indoor+outdoor personal baseline (~72% of ambient outdoor PM2.5)
    baseline_pm25 = round(max(5.0, aq.pm25_ugm3 * 0.72), 1)

    # Retention factor ranges (low_retention = stronger reduction, high_retention = conservative)
    commute_factors = {
        "unmasked_main_road": (1.00, 1.00),
        "enclosed_transit_or_carpool": (0.76, 0.88),
        "side_lanes_and_n95": (0.68, 0.82),
        "stay_indoors_wfh": (0.58, 0.75),
    }
    vent_factors = {
        "open_all_day": (1.00, 1.00),
        "peak_sealed_afternoon_airing": (0.60, 0.78),
    }
    cleaner_factors = {
        "none": (1.00, 1.00),
        "wet_mop_and_no_smoke": (0.76, 0.88),
        "diy_box_fan": (0.42, 0.62),
        "hepa_purifier": (0.28, 0.48),
    }

    c_low, c_high = commute_factors[s.commute_choice]
    v_low, v_high = vent_factors[s.ventilation_choice]
    i_low, i_high = cleaner_factors[s.indoor_cleaner_choice]

    sim_low = baseline_pm25 * c_low * v_low * i_low
    sim_high = baseline_pm25 * c_high * v_high * i_high

    if s.cooking_choice == "indoor_biomass_unvented":
        sim_low += 45.0
        sim_high += 90.0
    elif s.cooking_choice == "vented_or_outdoor_biomass":
        sim_low += 10.0
        sim_high += 22.0

    sim_low = round(max(3.0, sim_low), 1)
    sim_high = round(max(sim_low + 2.0, sim_high), 1)

    aqi_low = pm25_to_us_aqi(sim_low)
    aqi_high = pm25_to_us_aqi(sim_high)

    red_low = max(0, round((1.0 - (sim_high / baseline_pm25)) * 100))
    red_high = max(red_low, min(90, round((1.0 - (sim_low / baseline_pm25)) * 100)))

    cadr = compute_cadr_sizing(s.room_area_sqft, s.ceiling_height_m, lang)
    safe_win = derive_safe_ventilation_window(aq, lang)

    if s.cooking_choice == "indoor_biomass_unvented":
        summary = (
            "चेतावनी: बंद कमरे में लकड़ी/कोयला जलाने से घर के भीतर धुआँ बाहर से भी ज़्यादा हो सकता है। बाहर/दरवाज़े पर पकाने और खिड़कियों के सही समय से भारी सुधार होगा।"
            if hi
            else "Warning: unvented indoor biomass smoke can push indoor PM2.5 higher than outdoor smog. Moving cooking to an airy doorway and timing windows yields a huge gain."
        )
    else:
        summary = (
            f"इस संयोजन से आपका अनुमानित दैनिक PM2.5 संपर्क {baseline_pm25} µg/m³ से घटकर लगभग {sim_low}–{sim_high} µg/m³ (AQI ~{aqi_low}–{aqi_high}) रह सकता है।"
            if hi
            else f"This combination could bring your household's estimated daily PM2.5 exposure from ~{baseline_pm25} µg/m³ down to roughly {sim_low}–{sim_high} µg/m³ (equivalent AQI ~{aqi_low}–{aqi_high})."
        )

    why = ImpactExplainer(
        what_it_does=(
            "यह सिमुलेशन दिखाता है कि सफर, खिड़की के समय, घर की सफाई/फिल्टर और रसोई के धुएँ को एक साथ नियंत्रित करने से सांस में जाने वाले कण कैसे घटते हैं।"
            if hi
            else "Stacking commute protection, peak-hour window sealing, indoor dust/filter control, and clean cooking reduces total inhaled PM2.5 across the whole day."
        ),
        estimated_effect=(
            f"अनुमानित कमी: लगभग {red_low}–{red_high}% (यह एक शोध-आधारित सीमा है, सटीक माप नहीं)।"
            if hi
            else f"Estimated exposure change: roughly {red_low}–{red_high}% lower personal PM2.5 when combined consistently."
        ),
        confidence="Medium",
        estimate_note=(
            "आंकड़े घर की दरारों, कमरे के आकार और बाहरी हवा के अनुसार बदल सकते हैं।"
            if hi
            else "Figures are conservative research-based estimates and vary with room sealing, fan speed, and nearby traffic."
        ),
        who_benefits_most=(
            "बच्चे, बुजुर्ग और अस्थमा/COPD/हृदय रोग वाले सदस्य"
            if hi
            else "Children, older adults, and members with asthma, COPD, or heart conditions"
        ),
        effort_and_cost=(
            "कम से मुफ्त खर्च (विकल्प अनुसार)"
            if hi
            else "Free to moderate depending on indoor filter choice"
        ),
        source_citation="WHO 2021 AQG; EPA Indoor Air Quality & ASHRAE Filtration Models",
    )

    return WhatIfResponse(
        baseline_pm25_ugm3=baseline_pm25,
        simulated_pm25_low=sim_low,
        simulated_pm25_high=sim_high,
        simulated_aqi_low=aqi_low,
        simulated_aqi_high=aqi_high,
        reduction_pct_low=red_low,
        reduction_pct_high=red_high,
        safe_ventilation_window=safe_win,
        cadr_sizing=cadr,
        summary=summary,
        why_it_matters=why,
    )
