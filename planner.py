"""Personalized daily plan generator: LLM structured JSON + grounded scientific fallback."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Dict, List

from pydantic import ValidationError

from backend.llm_client import generate_structured_json
from backend.prompts import DAILY_PLAN_SYSTEM_PROMPT, get_daily_plan_json_schema
from backend.schemas import (
    AirQualityContext,
    AirSnapshotSummary,
    BudgetLevel,
    ConfidenceLevel,
    DailyPlan,
    ImpactExplainer,
    ImpactTodaySummary,
    IndoorChecklist,
    LanguageCode,
    RecommendationItem,
    TimelineActions,
    UserProfile,
)

logger = logging.getLogger(__name__)


def _t(lang: LanguageCode, en: str, hi: str) -> str:
    return hi if lang == "hi" else en


def _estimate_note(lang: LanguageCode) -> str:
    return _t(
        lang,
        "Figures are research-based estimates and vary with home sealing, weather, and nearby sources.",
        "ये आंकड़े शोध-आधारित अनुमान हैं और घर की सीलिंग व आसपास के धुएँ के अनुसार बदल सकते हैं।",
    )


def _make_item(
    *,
    item_id: str,
    title: str,
    action: str,
    cost_tier: BudgetLevel,
    category: str,
    what_it_does: str,
    estimated_effect: str,
    confidence: ConfidenceLevel,
    who_benefits_most: str,
    effort_and_cost: str,
    source_citation: str,
    lang: LanguageCode,
    time_window: str | None = None,
) -> RecommendationItem:
    return RecommendationItem(
        id=item_id,
        title=title,
        action=action,
        time_window=time_window,
        cost_tier=cost_tier,
        category=category,  # type: ignore[arg-type]
        why_it_matters=ImpactExplainer(
            what_it_does=what_it_does,
            estimated_effect=estimated_effect,
            confidence=confidence,
            estimate_note=_estimate_note(lang),
            who_benefits_most=who_benefits_most,
            effort_and_cost=effort_and_cost,
            source_citation=source_citation,
        ),
    )


def _sensitive_labels(profile: UserProfile, lang: LanguageCode) -> str:
    """Return comma-separated human-readable labels for sensitive household members."""
    age_map = {
        "infant_toddler": _t(lang, "young children", "छोटे बच्चे"),
        "school_child": _t(lang, "school-age kids", "स्कूली बच्चे"),
        "senior": _t(lang, "older adults", "बुजुर्ग"),
    }
    cond_map = {
        "asthma": _t(lang, "members with asthma", "अस्थमा से प्रभावित सदस्य"),
        "copd": _t(lang, "members with COPD", "COPD से प्रभावित सदस्य"),
        "heart_condition": _t(lang, "members with heart conditions", "हृदय रोग वाले सदस्य"),
        "pregnancy": _t(lang, "pregnant members", "गर्भवती सदस्य"),
    }
    tags = [lbl for key, lbl in age_map.items() if key in profile.age_groups]
    tags.extend(lbl for key, lbl in cond_map.items() if key in profile.health_conditions)
    return ", ".join(tags) if tags else _t(lang, "all household members", "परिवार के सभी सदस्य")


def _best_outdoor_window(aq: AirQualityContext, lang: LanguageCode) -> str:
    """Select the safest outdoor window from the diurnal hourly AQI curve."""
    if aq.hourly_outlook:
        best = min(aq.hourly_outlook, key=lambda p: p.pm25)
        if aq.aqi > 250:
            return _t(
                lang,
                f"Keep outdoor trips brief; lowest dip is expected around {best.time} (still ~AQI {best.aqi}, avoid heavy exercise).",
                f"बाहर जाना कम से कम रखें; सबसे कम प्रदूषण {best.time} के आसपास रह सकता है (फिर भी AQI ~{best.aqi}, भारी कसरत टालें)।",
            )
        if aq.aqi > 150:
            return _t(
                lang,
                f"Short errands are best around {best.time}–16:00 when sun warms the air and PM2.5 dips (near AQI {best.aqi}).",
                f"जरूरी काम के लिए {best.time} से 16:00 के बीच निकलना बेहतर है जब धूप से धुंध थोड़ी छंटती है (AQI ~{best.aqi})।",
            )
    if aq.aqi <= 100:
        return _t(
            lang,
            "Mid-morning to afternoon (10:00–16:30) offers good visibility and lower traffic buildup.",
            "सुबह 10:00 से शाम 4:30 के बीच बाहर टहलने और वेंटिलेशन के लिए अच्छा समय है।",
        )
    return _t(
        lang,
        "13:00–16:00 afternoon window is safest when wind mixing lowers ground-level smog.",
        "दोपहर 13:00–16:00 का समय सबसे सुरक्षित है जब हवा चलने से जमीनी धुंध कम होती है।",
    )


def _build_air_snapshot(aq: AirQualityContext, lang: LanguageCode) -> AirSnapshotSummary:
    """Create plain-language air snapshot + winter inversion context."""
    weather_summary = _t(
        lang,
        f"{aq.temperature_c}°C, {int(aq.humidity_pct)}% humidity, wind {aq.wind_kmh} km/h {aq.wind_direction}",
        f"{aq.temperature_c}°C तापमान, {int(aq.humidity_pct)}% नमी, हवा {aq.wind_kmh} km/h ({aq.wind_direction})",
    )
    inversion_note = _t(
        lang,
        f"Winter inversion risk: {aq.inversion_risk}. "
        + (
            "Cool, calm air traps smoke and exhaust close to the ground until midday."
            if aq.inversion_risk != "Low"
            else "Breeze is helping disperse surface particles faster today."
        ),
        f"सर्दियों में धुंध फँसने (Inversion) का जोखिम: {aq.inversion_risk}। "
        + (
            "ठंडी और शांत हवा दोपहर तक धुएँ को जमीन के पास रोके रखती है।"
            if aq.inversion_risk != "Low"
            else "हल्की हवा आज प्रदूषण को थोड़ा छांटने में मदद कर रही है।"
        ),
    )
    return AirSnapshotSummary(
        aqi=aq.aqi,
        aqi_band=aq.aqi_band,
        aqi_band_local=aq.aqi_band_local,
        main_pollutant=aq.main_pollutant,
        pm25_ugm3=aq.pm25_ugm3,
        pm10_ugm3=aq.pm10_ugm3,
        weather_summary=weather_summary,
        plain_language_meaning=aq.band_meaning,
        inversion_note=inversion_note,
    )


def _build_free_indoor_items(
    profile: UserProfile, who_most: str, lang: LanguageCode
) -> Dict[str, RecommendationItem]:
    """Build core zero-cost indoor protection items keyed by identifier."""
    is_biomass = profile.cooking_fuel in ("firewood_coal_biomass", "kerosene_or_mixed")

    window_seal = _make_item(
        item_id="free-window-timing",
        title=_t(lang, "Close street-facing windows during morning & night peaks", "सुबह और रात के पीक समय में सड़क वाली खिड़कियाँ बंद रखें"),
        action=_t(
            lang,
            "Keep outer windows shut from 06:00–10:30 and after 17:30. Tuck a rolled damp towel or old cloth along loose door/window gaps.",
            "सुबह 06:00–10:30 और शाम 17:30 के बाद बाहरी खिड़कियाँ बंद रखें। दरवाज़ों-खिड़कियों के नीचे की दरार में गीला तौलिया या कपड़ा लगाएँ।",
        ),
        time_window="06:00–10:30 & 17:30+",
        cost_tier="free",
        category="indoor",
        what_it_does=_t(lang, "Blocking cold, stagnant outdoor air slows fine PM2.5 particles from drifting into living and sleeping rooms.", "ठंडी और रुकी हुई बाहरी हवा को रोकने से सूक्ष्म PM2.5 कण कमरों के अंदर कम पहुँचते हैं।"),
        estimated_effect=_t(lang, "Keeping windows closed and sealing major gaps during smog peaks can keep indoor PM2.5 roughly 25–45% lower than outdoor air.", "पीक स्मॉग के समय खिड़कियाँ और दरारें बंद रखने से घर के अंदर PM2.5 बाहर की तुलना में लगभग 25–45% कम रह सकता है।"),
        confidence="Medium",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "5 min · Free (₹0 / $0)", "5 मिनट · मुफ्त (₹0)"),
        source_citation="EPA Indoor Air Quality Guide; Indoor-Outdoor PM2.5 I/O studies",
        lang=lang,
    )

    wet_mop = _make_item(
        item_id="free-wet-mop",
        title=_t(lang, "Wet mop floors & damp-wipe surfaces instead of dry sweeping", "सूखी झाड़ू की जगह गीला पोंछा लगाएँ"),
        action=_t(
            lang,
            "Use a damp mop or wet cloth on floors, window sills, and bed frames once daily so settled soot is removed rather than kicked back into breathing air.",
            "रोज़ एक बार फर्श और खिड़कियों पर गीला पोंछा या गीला कपड़ा फेरें ताकि बैठी हुई धूल फिर से हवा में न उड़े।",
        ),
        time_window="12:00–15:00",
        cost_tier="free",
        category="indoor",
        what_it_does=_t(lang, "Water traps settled dust and heavy particles so they leave the room instead of resuspending at child height.", "पानी धूल और कालिख को बांध लेता है जिससे वे बच्चों और बुजुर्गों की सांस के स्तर पर हवा में नहीं उड़ते।"),
        estimated_effect=_t(lang, "Replacing dry sweeping with wet cleaning can cut short-term indoor resuspended particulate spikes by roughly 20–40%.", "सूखी झाड़ू की जगह गीला पोंछा अपनाने से सफाई के दौरान उड़ने वाले धूल के कण लगभग 20–40% कम हो सकते हैं।"),
        confidence="Medium",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "15 min/day · Free (₹0 / $0)", "15 मिनट/दिन · मुफ्त (₹0)"),
        source_citation="WHO Household Air Pollution & Indoor Hygiene Guidance",
        lang=lang,
    )

    no_smoke = _make_item(
        item_id="free-no-indoor-smoke",
        title=_t(lang, "Pause indoor incense, mosquito coils, candles & tobacco smoke", "घर के अंदर अगरबत्ती, कॉइल, मोमबत्ती और धूम्रपान से बचें"),
        action=_t(
            lang,
            "Skip agarbatti/dhoop, burning mosquito coils, or smoking inside closed rooms today; use a bed net or liquid repellent if needed.",
            "बंद कमरे में अगरबत्ती, मच्छर कॉइल या बीड़ी-सिगरेट न जलाएँ; मच्छरों के लिए मच्छरदानी या लिक्विड का उपयोग करें।",
        ),
        cost_tier="free",
        category="indoor",
        what_it_does=_t(lang, "A single burning coil or incense stick inside a closed room releases concentrated ultrafine smoke particles directly into family lungs.", "बंद कमरे में एक मच्छर कॉइल या अगरबत्ती भी सीधे सांस लेने लायक जहरीले धुएँ के कण तेजी से बढ़ा देती है।"),
        estimated_effect=_t(lang, "Eliminating indoor smoldering items prevents sudden indoor PM2.5 jumps of 50–150+ µg/m³ in closed rooms.", "घर के अंदर धुआँ करने वाली चीजें बंद करने से कमरे में अचानक होने वाली 50–150+ µg/m³ की PM2.5 बढ़ोतरी रुकती है।"),
        confidence="High",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "0 min · Free (saves money)", "0 मिनट · मुफ्त (पैसे भी बचेंगे)"),
        source_citation="WHO 2021 AQG; Peer-reviewed mosquito coil & incense emission studies",
        lang=lang,
    )

    kitchen_vent = _make_item(
        item_id="free-kitchen-ventilation",
        title=_t(
            lang,
            "Cook in the most airy spot & keep kids away from stove smoke" if is_biomass else "Protect the home from cooking smoke & steam",
            "हवादार जगह पर खाना बनाएँ और बच्चों को चूल्हे के धुएँ से दूर रखें" if is_biomass else "खाना बनाते समय धुएँ को कमरों में फैलने से रोकें",
        ),
        action=_t(
            lang,
            (
                "Cook in an open courtyard or doorway facing outward wind, use dry split wood (never plastic/trash), cover pots with lids, and keep children and elders away from the stove."
                if is_biomass
                else "Run your kitchen exhaust fan or crack only the kitchen window while frying/tadka, and keep the bedroom door shut."
            ),
            (
                "खुले आँगन या दरवाज़े के पास हवा के रुख पर खाना बनाएँ, सूखी लकड़ी इस्तेमाल करें (प्लास्टिक/कचरा बिल्कुल नहीं), बर्तन ढककर पकाएँ और बच्चों-बुजुर्गों को चूल्हे से दूर रखें।"
                if is_biomass
                else "तड़का या तलने के समय किचन का एग्जॉस्ट फैन चलाएँ या सिर्फ किचन की खिड़की थोड़ी खोलें और बेडरूम का दरवाज़ा बंद रखें।"
            ),
        ),
        cost_tier="free",
        category="cooking",
        what_it_does=_t(lang, "Venting cooking fumes at the source and covering pots stops peak PM2.5 and nitrogen dioxide from spreading into sleeping areas.", "खाना पकने के स्थान पर ही धुआँ बाहर निकालने और बर्तन ढकने से PM2.5 व हानिकारक गैसें सोने के कमरों तक नहीं पहुँचतीं।"),
        estimated_effect=_t(lang, "Exhausting cooking fumes or shifting biomass cooking outdoors with dry fuel can lower bedroom PM2.5 exposure by roughly 40–70%.", "एग्जॉस्ट चलाने या सूखे ईंधन से हवादार जगह पर पकाने से घर के भीतर धुएँ का असर लगभग 40–70% तक घट सकता है।"),
        confidence="High",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "During meals · Free (₹0 / $0)", "खाना बनाते समय · मुफ्त (₹0)"),
        source_citation="WHO Guidelines for Indoor Air Quality: Household Fuel Combustion",
        lang=lang,
    )

    return {
        "window_seal": window_seal,
        "wet_mop": wet_mop,
        "no_smoke": no_smoke,
        "kitchen_vent": kitchen_vent,
    }


def _build_commute_and_mask(
    profile: UserProfile, who_most: str, lang: LanguageCode
) -> List[RecommendationItem]:
    """Select tailored commute guidance + N95/FFP2 respirator fit tips."""
    window = f"{profile.daily_schedule.morning_leave} & {profile.daily_schedule.evening_return}"
    if profile.commute_mode == "work_from_home":
        commute_item = _make_item(
            item_id="commute-wfh",
            title=_t(lang, "Combine short errands into midday hours", "बाहर के छोटे काम दोपहर में एक साथ निपटाएँ"),
            action=_t(lang, "Since you work from home, skip morning/evening trips and batch grocery or pharmacy errands between 13:00–16:00 with a snug N95/FFP2.", "घर से काम होने के कारण सुबह-शाम बाहर जाने से बचें; जरूरी सामान दोपहर 13:00–16:00 के बीच N95/FFP2 मास्क पहनकर ले आएँ।"),
            time_window="13:00–16:00",
            cost_tier="free",
            category="commute",
            what_it_does=_t(lang, "Midday sun breaks up ground-level inversion layers so ambient PM2.5 is usually lower than rush hour.", "दोपहर की धूप से जमीनी धुंध की परत टूटती है जिससे सुबह-शाम के मुकाबले हवा में कण कम होते हैं।"),
            estimated_effect=_t(lang, "Shifting short trips to early afternoon typically cuts outdoor PM2.5 exposure by roughly 15–35%.", "दोपहर में बाहर जाने से धुंध के पीक के मुकाबले लगभग 15–35% कम प्रदूषण का सामना करना पड़ता है।"),
            confidence="Medium",
            who_benefits_most=who_most,
            effort_and_cost=_t(lang, "Schedule shift · Free", "समय बदलाव · मुफ्त"),
            source_citation="CPCB Diurnal PM2.5 Profile Studies",
            lang=lang,
        )
    elif profile.commute_mode == "car":
        commute_item = _make_item(
            item_id="commute-car-recirc",
            title=_t(lang, "Use AC on 'Recirculate' & avoid idling in traffic", "कार में AC को 'Recirculate' पर रखें और इंजन बेकार न चलाएँ"),
            action=_t(lang, "Keep car windows closed and switch cabin airflow to Recirculate (inner loop) in heavy traffic; offer a carpool seat to a neighbor if safe.", "ट्रैफिक में कार के शीशे बंद रखें और AC रीसर्क्युलेशन मोड ऑन करें; हो सके तो पड़ोसी या सहकर्मी के साथ कारपूल करें।"),
            time_window=window,
            cost_tier="free",
            category="commute",
            what_it_does=_t(lang, "Recirculate mode filters existing cabin air through the cabin filter instead of pulling tailpipe exhaust straight inside.", "रीसर्क्युलेशन मोड बाहर के सीधे एग्जॉस्ट धुएँ को अंदर खींचने से रोककर केबिन की हवा को फिल्टर करता है।"),
            estimated_effect=_t(lang, "Switching from fresh-air intake to cabin recirculation on busy roads reduces in-car PM2.5 by roughly 40–75%.", "व्यस्त सड़कों पर रीसर्क्युलेशन मोड चालू करने से कार के अंदर PM2.5 लगभग 40–75% तक कम हो सकता है।"),
            confidence="High",
            who_benefits_most=who_most,
            effort_and_cost=_t(lang, "1 button tap · Free", "1 बटन · मुफ्त"),
            source_citation="Peer-reviewed In-Vehicle Exposure Studies (Atmospheric Environment)",
            lang=lang,
        )
    elif profile.commute_mode == "public_transit":
        commute_item = _make_item(
            item_id="commute-transit",
            title=_t(lang, "Prefer enclosed metro/AC bus & stand back from curb", "मेट्रो/बंद बस चुनें और सड़क के किनारे से थोड़ा पीछे खड़े हों"),
            action=_t(lang, "Wait 2–3 meters back from idling buses/autos at stops, walk along tree-lined side lanes instead of main arterial roads, and wear an N95/FFP2.", "स्टॉप पर गाड़ियों के धुएँ से 2-3 मीटर पीछे खड़े हों, मुख्य हाईवे की बजाय अंदरूनी गलियों से चलें और N95/FFP2 मास्क पहनें।"),
            time_window=window,
            cost_tier="free",
            category="commute",
            what_it_does=_t(lang, "Moving just a few meters away from tailpipes and main lanes sharply reduces freshly emitted ultrafine soot.", "गाड़ियों के साइलेंसर और मुख्य सड़क से कुछ कदम दूर चलने से ताज़ा जहरीले धुएँ की मात्रा तेजी से घटती है।"),
            estimated_effect=_t(lang, "Taking low-traffic side streets over main roads can reduce commuter PM2.5 exposure by roughly 15–30%.", "मुख्य सड़क के बजाय कम ट्रैफिक वाली गलियों से चलने पर धुएँ का असर लगभग 15–30% कम हो सकता है।"),
            confidence="Medium",
            who_benefits_most=who_most,
            effort_and_cost=_t(lang, "Route choice · Free", "रास्ता बदलना · मुफ्त"),
            source_citation="WHO Urban Transport & Air Pollution Exposure Reviews",
            lang=lang,
        )
    else:
        commute_item = _make_item(
            item_id="commute-active-route",
            title=_t(lang, "Take side lanes, slow your pace, or share a bus/metro ride", "अंदरूनी गलियों से जाएँ, रफ्तार धीमी रखें या बस/मेट्रो चुनें"),
            action=_t(lang, "On high-AQI days, avoid brisk walking or cycling on main roads (faster breathing pulls particles deeper). Use side streets and consider bus/metro when AQI > 200.", "अधिक प्रदूषण वाले दिनों में मुख्य सड़क पर तेज चलने से बचें क्योंकि तेज सांस से कण फेफड़ों में गहरे जाते हैं; अंदरूनी गलियाँ या बस/मेट्रो चुनें।"),
            time_window=window,
            cost_tier="low",
            category="commute",
            what_it_does=_t(lang, "Calm breathing on low-traffic side lanes lowers both the concentration of exhaust and the volume of air inhaled per minute.", "कम ट्रैफिक वाले रास्ते पर आराम से चलने से फेफड़ों में जाने वाली प्रदूषित हवा की मात्रा काफी कम हो जाती है।"),
            estimated_effect=_t(lang, "Using back-streets and avoiding heavy exertion cuts inhaled particle dose by roughly 20–40%.", "भीड़भाड़ वाली सड़क से बचकर आराम से चलने पर शरीर में जाने वाले कण लगभग 20–40% घट सकते हैं।"),
            confidence="Medium",
            who_benefits_most=who_most,
            effort_and_cost=_t(lang, "5 min extra · Free to low bus fare", "5 मिनट अतिरिक्त · मुफ्त या कम बस किराया"),
            source_citation="EPA Particle Pollution & Physical Activity Guidance",
            lang=lang,
        )

    mask_item = _make_item(
        item_id="mask-n95-fit",
        title=_t(lang, "Wear a snug N95 / FFP2 / KN95 mask (check the nose seal)", "सही फिटिंग वाला N95 / FFP2 मास्क पहनें (नाक के पास सील जाँचें)"),
        action=_t(lang, "Pinch the metal nose bridge firmly with both hands, make sure straps hug behind ears/head with zero side gaps, and replace when damp or breathing feels hard. Cloth or surgical masks do not block fine PM2.5.", "मास्क की धातु की पट्टी को नाक पर दोनों हाथों से अच्छी तरह दबाएँ ताकि किनारे से हवा न घुसे। कपड़े या नीले सर्जिकल मास्क PM2.5 को नहीं रोक पाते।"),
        cost_tier="low",
        category="mask",
        what_it_does=_t(lang, "Electrostatic melt-blown fibers in an N95/FFP2 capture microscopic PM2.5 particles only when air passes through the filter rather than leaking around the edges.", "N95/FFP2 के विशेष फाइबर हवा के सूक्ष्म कणों को तभी छानते हैं जब किनारों से बिना लीक हुए सारी हवा मास्क के आर-पार जाए।"),
        estimated_effect=_t(lang, "A properly fitted N95/FFP2 filters 90–95%+ of fine PM2.5 particles (leaky fit drops protection sharply to ~40–60%).", "अच्छी तरह फिट N95/FFP2 मास्क लगभग 90–95% तक PM2.5 छान सकता है (ढीला होने पर असर ~40–60% रह जाता है)।"),
        confidence="High",
        who_benefits_most=_t(lang, "Commuters, outdoor workers, and older kids/adults (note: masks are not for children under 2)", "बाहर आने-जाने वाले, दोपहिया चालक, बड़े बच्चे व वयस्क (ध्यान: 2 साल से छोटे बच्चों को मास्क न पहनाएँ)"),
        effort_and_cost=_t(lang, "30 sec fit check · ~₹50–₹120 ($0.75–$1.50), reusable ~5–7 days", "30 सेकंड · ~₹50–₹120 (5–7 दिन उपयोग)"),
        source_citation="NIOSH / BIS IS 9473 N95 & FFP2 Respirator Standards",
        lang=lang,
    )
    return [commute_item, mask_item]


def _build_health_priority(
    profile: UserProfile, aq: AirQualityContext, who_most: str, lang: LanguageCode
) -> RecommendationItem:
    """Build top household health protection priority based on sensitivities."""
    has_resp = any(
        c in profile.health_conditions for c in ("asthma", "copd", "heart_condition", "pregnancy")
    )
    if has_resp:
        return _make_item(
            item_id="priority-sensitive-health",
            title=_t(lang, "Keep sensitive members indoors during peaks & keep rescue meds handy", "संवेदनशील सदस्यों को पीक समय में घर में रखें और दवाइयाँ पास रखें"),
            action=_t(lang, f"With AQI at {aq.aqi} ({aq.aqi_band}), keep {who_most} inside during morning/evening smog. Keep prescribed inhalers or daily heart/lung medicines within easy reach.", f"AQI {aq.aqi} होने के कारण {who_most} को सुबह-शाम घर के अंदर रखें। डॉक्टर द्वारा दी गई इनहेलर या नियमित दवा हमेशा हाथ के पास रखें।"),
            cost_tier="free",
            category="routine",
            what_it_does=_t(lang, "Avoiding peak outdoor PM2.5 reduces airway inflammation and lowers the chance of sudden asthma or cardiovascular flare-ups.", "अधिक प्रदूषण वाले समय में बाहर न निकलने से फेफड़ों में सूजन और अचानक सांस फूलने या अस्थमा दौरे का खतरा कम होता है।"),
            estimated_effect=_t(lang, "Staying indoors during peak hours can cut daily personal PM2.5 dose by roughly 30–55% compared to outdoor exposure.", "पीक घंटों में घर के अंदर रहने से दिन भर में सांस के साथ जाने वाले PM2.5 कण लगभग 30–55% कम हो सकते हैं।"),
            confidence="High",
            who_benefits_most=who_most,
            effort_and_cost=_t(lang, "Routine adjustment · Free (₹0 / $0)", "दिनचर्या में बदलाव · मुफ्त (₹0)"),
            source_citation="WHO 2021 AQG; GINA Asthma Environmental Trigger Guidance",
            lang=lang,
        )
    return _make_item(
        item_id="priority-outdoor-shift",
        title=_t(lang, "Move workouts indoors & protect school/senior routines", "कसरत घर के अंदर करें और बच्चों/बुजुर्गों की दिनचर्या सुरक्षित रखें"),
        action=_t(lang, f"Skip outdoor jogging or heavy play while AQI is {aq.aqi}. Do light indoor stretching, and schedule short errands during midday.", f"AQI {aq.aqi} होने पर बाहर दौड़ना या भारी खेल टालें। घर के अंदर हल्की स्ट्रेचिंग करें और जरूरी काम दोपहर में करें।"),
        cost_tier="free",
        category="routine",
        what_it_does=_t(lang, "Hard exercise increases breathing volume 5–10x, pulling far more fine particles deep into the lungs.", "तेज कसरत में सांस 5–10 गुना गहरी और तेज चलती है, जिससे ज्यादा सूक्ष्म कण फेफड़ों की गहराई तक पहुँचते हैं।"),
        estimated_effect=_t(lang, "Shifting vigorous exercise indoors on polluted days can reduce total inhaled PM2.5 during that hour by roughly 45–75%.", "प्रदूषित दिनों में कसरत घर के अंदर करने से उस घंटे में फेफड़ों में जाने वाला प्रदूषण लगभग 45–75% घट सकता है।"),
        confidence="High",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "Same workout time · Free (₹0 / $0)", "समय वही · मुफ्त (₹0)"),
        source_citation="EPA Particle Pollution & Exercise Guidelines",
        lang=lang,
    )


def _build_timeline(
    profile: UserProfile,
    aq: AirQualityContext,
    free_items: Dict[str, RecommendationItem],
    commute_item: RecommendationItem,
    who_most: str,
    lang: LanguageCode,
) -> TimelineActions:
    """Build Morning, Daytime, and Evening action sequences."""
    school_en = (
        " For the school run, pack a spare N95/FFP2 for older kids and ask the school to move morning assembly indoors."
        if profile.daily_schedule.school_run
        else ""
    )
    school_hi = (
        " स्कूल जाते समय बड़े बच्चों को N95/FFP2 मास्क पहनाएँ और स्कूल से सुबह की प्रार्थना अंदर कराने का अनुरोध करें।"
        if profile.daily_schedule.school_run
        else ""
    )

    morning_seal = _make_item(
        item_id="timeline-morning-seal",
        title=_t(lang, "Keep morning air out & prep commute protection", "सुबह की जहरीली धुंध अंदर न आने दें और सफर की तैयारी करें"),
        action=_t(lang, f"Before leaving around {profile.daily_schedule.morning_leave}, keep outer windows closed and check your N95/FFP2 seal.{school_en}", f"सुबह करीब {profile.daily_schedule.morning_leave} बजे निकलने से पहले बाहरी खिड़कियाँ बंद रखें और N95/FFP2 मास्क की सील जाँचें।{school_hi}"),
        time_window=f"06:00–{profile.daily_schedule.morning_leave}",
        cost_tier="free",
        category="routine",
        what_it_does=free_items["window_seal"].why_it_matters.what_it_does,
        estimated_effect=free_items["window_seal"].why_it_matters.estimated_effect,
        confidence="Medium",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "5 min · Free (₹0 / $0)", "5 मिनट · मुफ्त (₹0)"),
        source_citation=free_items["window_seal"].why_it_matters.source_citation,
        lang=lang,
    )

    high_aqi = aq.aqi >= 151
    daytime_airing = _make_item(
        item_id="timeline-daytime-airing",
        title=_t(lang, "Brief afternoon airing only during lowest smog dip" if high_aqi else "Open windows midday for fresh cross-ventilation", "दोपहर में कम धुंध के समय थोड़ी देर ताज़ा हवा अंदर लें" if high_aqi else "दोपहर में खिड़कियाँ खोलकर घर में क्रॉस-वेंटिलेशन करें"),
        action=_t(lang, "Open windows for 15–20 minutes between 13:30–15:30 to flush stale CO2 and kitchen fumes, then close again before evening cooling." if high_aqi else "Open opposite windows between 11:00–16:00 to refresh indoor air.", "बासी हवा और रसोई की भाप निकालने के लिए दोपहर 13:30–15:30 के बीच 15–20 मिनट खिड़कियाँ खोलें, फिर शाम से पहले बंद कर दें।" if high_aqi else "ताज़ा हवा के लिए 11:00–16:00 के बीच आमने-सामने की खिड़कियाँ खोलें।"),
        time_window="13:30–15:30",
        cost_tier="free",
        category="indoor",
        what_it_does=_t(lang, "Short midday airing clears trapped indoor CO2 and cooking gases at the time of day when outdoor smog is typically thinnest.", "दोपहर में थोड़ी देर खिड़की खोलने से घर में जमा CO2 और खाना बनाने की गैसें निकल जाती हैं जब बाहर धुंध सबसे कम होती है।"),
        estimated_effect=_t(lang, "A 15-minute afternoon cross-breeze lowers indoor CO2 and cooking VOCs by roughly 30–60% without letting peak morning smog in.", "दोपहर में 15 मिनट की क्रॉस-हवा से घर की बासी गैसें लगभग 30–60% कम हो जाती हैं और सुबह-शाम की धुंध भी अंदर नहीं आती।"),
        confidence="Medium",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "1 min · Free (₹0 / $0)", "1 मिनट · मुफ्त (₹0)"),
        source_citation="ASHRAE Residential Ventilation & Diurnal PM2.5 Guidance",
        lang=lang,
    )

    ret_time = profile.daily_schedule.evening_return
    evening_window = f"17:30–{ret_time}" if ret_time > "17:30" else f"{ret_time}–20:00"
    evening_wash = _make_item(
        item_id="timeline-evening-wash",
        title=_t(lang, "Close up before sunset & wash face/hands on return", "सूर्यास्त से पहले खिड़कियाँ बंद करें और घर आकर हाथ-मुँह धोएँ"),
        action=_t(lang, f"Shut windows by 17:30 before temperature drops. After returning around {ret_time}, wash hands/face, rinse nose gently with clean water/saline if irritated, and avoid evening outdoor walks.", f"शाम 17:30 तक खिड़कियाँ बंद कर दें। {ret_time} बजे घर लौटकर हाथ-मुँह धोएँ, नाक साफ करें और शाम की बाहरी सैर टालें।"),
        time_window=evening_window,
        cost_tier="free",
        category="routine",
        what_it_does=_t(lang, "Washing exposed skin and nasal passages removes trapped dust and pollen before you sleep, while early window closing blocks evening traffic inversion.", "हाथ-मुँह धोने से जमी धूल साफ होती है और शाम को जल्दी खिड़कियाँ बंद करने से ट्रैफिक व सर्द हवा की धुंध घर में नहीं आती।"),
        estimated_effect=_t(lang, "Early evening sealing plus basic hygiene helps reduce nighttime throat irritation and lowers indoor overnight PM2.5 by roughly 20–40%.", "शाम को समय पर खिड़कियाँ बंद करने व सफाई से रात की गले की खराश घटती है और कमरे का PM2.5 लगभग 20–40% कम रह सकता है।"),
        confidence="Medium",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "3 min · Free (₹0 / $0)", "3 मिनट · मुफ्त (₹0)"),
        source_citation="WHO Household Environmental Health Guidance",
        lang=lang,
    )

    return TimelineActions(
        best_outdoor_window=_best_outdoor_window(aq, lang),
        morning=[morning_seal, commute_item],
        daytime=[daytime_airing, free_items["wet_mop"]],
        evening=[evening_wash, free_items["no_smoke"]],
    )


def _build_indoor_checklist(
    free_items: Dict[str, RecommendationItem], who_most: str, lang: LanguageCode
) -> IndoorChecklist:
    """Build ranked indoor air checklist: free -> low-cost -> optional purchase."""
    diy_filter = _make_item(
        item_id="lowcost-diy-fan-filter",
        title=_t(lang, "DIY Box-Fan Filter (Corsi-Rosenthal style) for 1 bedroom", "एक कमरे के लिए कम खर्चे वाला DIY बॉक्स-फैन फिल्टर"),
        action=_t(lang, "Tape a pleated MERV-13 (or HEPA replacement) filter snugly to the back of a standard table/box fan in the bedroom where children or seniors sleep. Never leave an unattended or overheating fan running.", "बच्चों या बुजुर्गों के सोने वाले कमरे में सामान्य पंखे के पीछे MERV-13 या HEPA रिप्लेसमेंट फिल्टर टेप से सील करके लगाएँ (पंखा गर्म न हो, इसका ध्यान रखें)।"),
        cost_tier="low",
        category="indoor",
        what_it_does=_t(lang, "The fan pulls room air through high-efficiency pleated media, trapping fine PM2.5 continuously inside one closed room.", "पंखा कमरे की हवा को प्लीटेड फिल्टर से गुजारता है जिससे बंद कमरे में तैरते PM2.5 कण लगातार छनते रहते हैं।"),
        estimated_effect=_t(lang, "Lab and classroom tests show DIY fan-filter boxes can cut single-room PM2.5 by roughly 40–65% at a fraction of commercial purifier cost.", "लैब और स्कूल परीक्षणों के अनुसार DIY फैन-फिल्टर बंद कमरे का PM2.5 लगभग 40–65% तक कम कर सकता है।"),
        confidence="High",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "20 min setup · ~₹1,500–₹2,800 ($20–$35)", "20 मिनट · ~₹1,500–₹2,800"),
        source_citation="ASHRAE / UC Davis & Harvard Healthy Buildings DIY Air Cleaner Studies",
        lang=lang,
    )

    weatherstrip = _make_item(
        item_id="lowcost-weatherstrip",
        title=_t(lang, "Seal loose door & window gaps with foam tape", "दरवाज़ों और खिड़कियों की दरारों में फोम टेप लगाएँ"),
        action=_t(lang, "Stick self-adhesive foam weatherstripping or draft stoppers along gaps on main balconies and front doors (especially helpful for drafty windows).", "मुख्य दरवाज़े और बालकनी की खिड़कियों के किनारों पर सस्ती फोम सील या ड्राफ्ट स्टॉपर लगाएँ ताकि बाहर की धुंध कम घुसे।"),
        cost_tier="low",
        category="indoor",
        what_it_does=_t(lang, "Reducing air leaks lowers the rate at which polluted outdoor air replaces cleaner indoor air.", "दरारें बंद होने से बाहर की प्रदूषित हवा धीरे-धीरे भी कमरे के अंदर नहीं आ पाती।"),
        estimated_effect=_t(lang, "Weatherstripping leaky frames can cut passive indoor-outdoor air infiltration by roughly 15–30%.", "ढीले फ्रेम सील करने से बाहर से अंदर आने वाली धुंध में लगभग 15–30% की कमी आ सकती है।"),
        confidence="Medium",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "30 min · ~₹150–₹400 ($3–$6)", "30 मिनट · ~₹150–₹400"),
        source_citation="Lawrence Berkeley National Lab Residential Infiltration Research",
        lang=lang,
    )

    plants_honest = _make_item(
        item_id="lowcost-plants-honest-aid",
        title=_t(lang, "Indoor plants: a minor comfort aid — NOT a smog fix", "घर के पौधे: हल्का सुकून देते हैं — स्मॉग का इलाज नहीं हैं"),
        action=_t(lang, "Keep hardy indoor plants (like snake plant or pothos) for calm greenery and slight humidity, but rely on sealing windows, wet mopping, or filtration for real PM2.5 protection.", "स्नेक प्लांट या मनी प्लांट जैसे पौधे सुंदरता और थोड़ी नमी के लिए रखें, लेकिन PM2.5 से असली बचाव के लिए खिड़की बंद करने, गीले पोंछे या फिल्टर पर ही भरोसा करें।"),
        cost_tier="low",
        category="indoor",
        what_it_does=_t(lang, "Potted plants offer slight psychological comfort and leaf dust settling, but lack the airflow needed to scrub PM2.5 from a lived-in room.", "गमलों के पौधे मन को सुकून देते हैं, पर उनमें एक कमरे की हवा से सूक्ष्म PM2.5 तेजी से साफ करने की क्षमता नहीं होती।"),
        estimated_effect=_t(lang, "Peer-reviewed chamber reviews find normal houseplants remove <1–5% of airborne PM2.5 in real homes (negligible compared to filtration or sealing).", "वैज्ञानिक समीक्षाओं के अनुसार सामान्य घरेलू पौधे असली कमरे में केवल <1–5% PM2.5 ही घटा पाते हैं।"),
        confidence="High",
        who_benefits_most=_t(lang, "All household members (clarity prevents false security)", "पूरा परिवार (सही जानकारी गलत भरोसे से बचाती है)"),
        effort_and_cost=_t(lang, "Low · ~₹100–₹300 ($2–$5) optional", "कम · ~₹100–₹300 (वैकल्पिक)"),
        source_citation="Cummings & Waring (2020), Journal of Exposure Science & Environmental Epidemiology",
        lang=lang,
    )

    hepa_purchase = _make_item(
        item_id="purchase-hepa-cadr",
        title=_t(lang, "Optional purchase: True HEPA purifier sized to your room (CADR check)", "वैकल्पिक खरीद: कमरे के आकार के अनुसार सही CADR वाला True HEPA प्यूरीफायर"),
        action=_t(lang, "If your budget allows a purifier for a sleeping room, choose True HEPA H13/H14 (no ionizer/ozone mode). Match CADR to room size: e.g., ~250–350 m³/h CADR for a 180–280 sq ft bedroom so it cleans air 4–5 times/hour.", "यदि बजट अनुमति दे, तो सोने के कमरे के लिए True HEPA H13 प्यूरीफायर चुनें (ऑयनाइज़र/ओज़ोन मोड न लें)। 180–280 वर्ग फुट कमरे के लिए ~250–350 m³/h CADR देखें।"),
        cost_tier="moderate",
        category="indoor",
        what_it_does=_t(lang, "A True HEPA filter captures ≥99.95% of particles per pass; matching CADR to room volume ensures 4–5 air changes per hour with doors shut.", "True HEPA फिल्टर हवा से सूक्ष्म कणों को लगातार छानता है; सही CADR होने पर कमरे की हवा हर घंटे 4–5 बार साफ होती है।"),
        estimated_effect=_t(lang, "Properly sized HEPA purifiers in a closed bedroom can reduce indoor PM2.5 by roughly 55–80%.", "बंद कमरे में सही क्षमता का HEPA प्यूरीफायर लगाने से कमरे का PM2.5 लगभग 55–80% तक घट सकता है।"),
        confidence="High",
        who_benefits_most=who_most,
        effort_and_cost=_t(lang, "1 min filter check · ~₹6,500–₹14,000 ($80–$180) + filter; skip safely if over budget", "1 मिनट · ~₹6,500–₹14,000 (बजट के बाहर हो तो ऊपर के मुफ्त/DIY उपाय अपनाएँ)"),
        source_citation="EPA Guide to Air Cleaners in the Home; AHAM CADR Sizing Standard",
        lang=lang,
    )

    return IndoorChecklist(
        free=[
            free_items["window_seal"],
            free_items["wet_mop"],
            free_items["no_smoke"],
            free_items["kitchen_vent"],
        ],
        low_cost=[diy_filter, weatherstrip, plants_honest],
        purchase=[hepa_purchase],
    )


def _build_sustainable_swap(
    profile: UserProfile, who_most: str, lang: LanguageCode
) -> RecommendationItem:
    """Select one high-leverage sustainable swap tailored to cooking fuel or commute."""
    is_biomass = profile.cooking_fuel in ("firewood_coal_biomass", "kerosene_or_mixed")
    if is_biomass:
        return _make_item(
            item_id="swap-clean-cooking",
            title=_t(lang, "Zero-waste fuel prep & community clean-cooking transition", "सूखे ईंधन का सुरक्षित उपयोग और स्वच्छ ईंधन (LPG/उन्नत चूल्हा) की ओर कदम"),
            action=_t(lang, "Never burn plastic, painted wood, or damp leaves in cooking/heating fires (they emit toxic dioxins). Dry firewood in sunlight, use an improved rocket-style stove if available, and explore local Ujjwala / clean-fuel subsidies.", "चूल्हे या अलाव में प्लास्टिक, पेंट की लकड़ी या गीले पत्ते न जलाएँ। सूखी लकड़ी इस्तेमाल करें, संभव हो तो उन्नत कम-धुएँ वाला चूल्हा अपनाएँ और सरकारी LPG सब्सिडी योजना की जानकारी लें।"),
            cost_tier="free" if profile.budget_level == "free" else "low",
            category="swap",
            what_it_does=_t(lang, "Avoiding damp biomass and plastics cuts dense black carbon and toxic chemical smoke right at home and on your street.", "गीली लकड़ी और प्लास्टिक न जलाने से घर और मोहल्ले में काला धुआँ और जहरीली गैसें तुरंत कम होती हैं।"),
            estimated_effect=_t(lang, "Switching from damp/plastic-mixed fires to dry fuel or cleaner LPG/improved stoves cuts household smoke PM2.5 by roughly 50–85%.", "गीले ईंधन व प्लास्टिक की जगह सूखी लकड़ी या स्वच्छ LPG पर जाने से घरेलू धुआँ लगभग 50–85% तक कम हो सकता है।"),
            confidence="High",
            who_benefits_most=who_most,
            effort_and_cost=_t(lang, "Ongoing habit · Free fuel sorting (subsidies vary)", "नियमित आदत · मुफ्त छँटाई / सब्सिडी अनुसार"),
            source_citation="WHO Household Air Pollution Guidelines; Global Alliance for Clean Cookstoves",
            lang=lang,
        )
    if profile.commute_mode == "car":
        return _make_item(
            item_id="swap-carpool-transit",
            title=_t(lang, "Swap 2 solo car commutes this week for carpool or metro", "इस हफ्ते 2 दिन अकेले कार चलाने की जगह कारपूल या मेट्रो चुनें"),
            action=_t(lang, "Share your morning school or office car trip with one neighbor family, or ride the metro/bus twice this week, and always turn off the engine at long signals (>30s).", "स्कूल या ऑफिस के सफर में किसी पड़ोसी परिवार के साथ कारपूल करें या हफ्ते में दो दिन मेट्रो चुनें, और लाल बत्ती (>30 सेकंड) पर इंजन बंद करें।"),
            cost_tier="free",
            category="swap",
            what_it_does=_t(lang, "Fewer idling tailpipes during winter mornings directly lowers street-level nitrogen oxides and fine road dust.", "सर्दियों की सुबह कम गाड़ियाँ चलने और इंजन बंद रखने से सड़क स्तर पर जहरीली गैसें और धुआँ सीधे कम होता है।"),
            estimated_effect=_t(lang, "Sharing rides 2 days/week cuts your household's weekly tailpipe emissions by roughly 35–40%.", "हफ्ते में 2 दिन कारपूल करने से आपके सफर का धुआँ लगभग 35–40% घटता है।"),
            confidence="High",
            who_benefits_most=_t(lang, "Neighborhood walkers, schoolchildren, and commuters", "पैदल यात्री, स्कूली बच्चे और मोहल्ला"),
            effort_and_cost=_t(lang, "10 min coordination · Saves fuel money", "10 मिनट तालमेल · ईंधन की बचत"),
            source_citation="EEA / CPCB Urban Transport Emissions Guidance",
            lang=lang,
        )
    return _make_item(
        item_id="swap-no-waste-burning",
        title=_t(lang, "Compost dry winter leaves instead of neighborhood burning", "सर्दियों की सूखी पत्तियाँ व कचरा जलाने के बजाय खाद बनाएँ"),
        action=_t(lang, "Keep a small garden bin or ask your RWA/building guard not to burn swept winter leaves or garbage in the morning—pile them for municipal pickup or leaf compost.", "सुबह इकट्ठा की गई सूखी पत्तियाँ या कचरा जलाने से गार्ड/RWA को विनम्रता से मना करें और खाद या नगर निगम गाड़ी में दें।"),
        cost_tier="free",
        category="swap",
        what_it_does=_t(lang, "Open leaf and waste fires release dense, unfiltered smoke at ground level right when morning inversion traps pollution.", "खुले में पत्तियाँ या कचरा जलाने से सुबह जमीन के ठीक पास घना धुआँ फैल जाता है जो घंटों अटका रहता है।"),
        estimated_effect=_t(lang, "Preventing one morning trash/leaf burn avoids localized PM2.5 plumes of 100–300+ µg/m³ for nearby homes.", "सुबह एक बार कचरा/पत्ती जलाना रोकने से आसपास के घरों में 100–300+ µg/m³ के जहरीले धुएँ का झोंका रुकता है।"),
        confidence="High",
        who_benefits_most=_t(lang, "Ground-floor apartments, children, and older adults nearby", "ग्राउंड फ्लोर के घर, बच्चे और बुजुर्ग"),
        effort_and_cost=_t(lang, "5 min conversation · Free (₹0 / $0)", "5 मिनट बातचीत · मुफ्त (₹0)"),
        source_citation="CPCB Open Biomass Burning Advisory; UNEP Clean Air Action",
        lang=lang,
    )


def build_grounded_plan(profile: UserProfile, aq: AirQualityContext) -> DailyPlan:
    """Deterministic, peer-reviewed-grounded daily plan generator & safe fallback."""
    lang = profile.language
    who_most = _sensitive_labels(profile, lang)
    is_biomass = profile.cooking_fuel in ("firewood_coal_biomass", "kerosene_or_mixed")

    free_items = _build_free_indoor_items(profile, who_most, lang)
    commute_item, mask_item = _build_commute_and_mask(profile, who_most, lang)
    health_priority = _build_health_priority(profile, aq, who_most, lang)

    second_priority = (
        free_items["kitchen_vent"]
        if (is_biomass or profile.kitchen_type == "enclosed_no_exhaust")
        else free_items["window_seal"]
    )
    third_priority = (
        mask_item if (aq.aqi >= 151 and profile.commute_mode != "work_from_home") else commute_item
    )

    return DailyPlan(
        plan_id=str(uuid.uuid4())[:8],
        generated_at=datetime.now(timezone.utc).isoformat(),
        language=lang,
        generation_mode="grounded_fallback",
        model_used="grounded-evidence-engine-v1",
        air_snapshot=_build_air_snapshot(aq, lang),
        top_3_priorities=[health_priority, second_priority, third_priority],
        timeline=_build_timeline(profile, aq, free_items, commute_item, who_most, lang),
        commute_and_mask_guidance=[commute_item, mask_item],
        indoor_air_checklist=_build_indoor_checklist(free_items, who_most, lang),
        sustainable_swap_of_the_week=_build_sustainable_swap(profile, who_most, lang),
        your_impact_today=ImpactTodaySummary(
            summary=_t(
                lang,
                f"Following your free timing, window-sealing, wet-mopping, and mask steps can meaningfully cut the pollution your {profile.household_size}-person household breathes today.",
                f"आज के मुफ्त समय-निर्धारण, खिड़की बंद रखने, गीले पोंछे और मास्क के उपायों से आपके {profile.household_size} सदस्यों वाले परिवार का प्रदूषण संपर्क काफी कम हो सकता है।",
            ),
            estimated_exposure_reduction_range=_t(
                lang,
                "Roughly 30–55% lower personal PM2.5 exposure (estimate; up to ~65% with DIY/HEPA bedroom filtration)",
                "लगभग 30–55% कम PM2.5 संपर्क (अनुमान; DIY/HEPA फिल्टर के साथ ~65% तक)",
            ),
            free_actions_count=6,
            who_context_note=_t(
                lang,
                f"Today's PM2.5 ({aq.pm25_ugm3} µg/m³) is about {aq.who_pm25_ratio}× the WHO 24-hour guideline (15 µg/m³). Every clean-air hour at home counts.",
                f"आज का PM2.5 ({aq.pm25_ugm3} µg/m³) WHO के 24-घंटे के मानक (15 µg/m³) से लगभग {aq.who_pm25_ratio} गुना है। घर के अंदर बिताया हर साफ घंटा सेहत बचाता है।",
            ),
            encouragement_note=_t(
                lang,
                "Small, steady free steps protect lungs today without needing expensive gear. Focus on your top 3 priorities first.",
                "महंगे उपकरण के बिना भी छोटे और नियमित कदम आपके परिवार के फेफड़ों की रक्षा करते हैं। पहले आज की शीर्ष 3 प्राथमिकताओं से शुरुआत करें।",
            ),
        ),
        medical_safety_note=_t(
            lang,
            "Not medical advice: This guide supports daily prevention only. Seek urgent medical care right away if anyone has chest pain, severe trouble breathing, bluish lips, dizziness, or wheezing not relieved by a rescue inhaler.",
            "चिकित्सा सलाह नहीं: यह गाइड केवल रोज़मर्रा के बचाव के लिए है। यदि किसी को सीने में दर्द, गंभीर सांस फूलना, होंठ नीले पड़ना, चक्कर आना या इनहेलर से भी राहत न मिले, तो तुरंत डॉक्टर या आपातकालीन सेवा (112/108) से संपर्क करें।",
        ),
        sources_cited=[
            "WHO Global Air Quality Guidelines (2021)",
            "US EPA AQI & India CPCB National Air Quality Index",
            "ASHRAE / Harvard Healthy Buildings Filtration Guidance",
            "NIOSH / BIS N95 & FFP2 Respirator Fit Standards",
        ],
    )


async def generate_daily_plan(profile: UserProfile, aq: AirQualityContext) -> DailyPlan:
    """Generate a structured, schema-validated DailyPlan via LLM with grounded fallback."""
    user_payload = json.dumps(
        {
            "task": "Generate a personalized DailyPlan JSON strictly matching the schema.",
            "requested_language": profile.language,
            "household_profile": profile.model_dump(),
            "live_air_quality": aq.model_dump(),
            "json_schema": get_daily_plan_json_schema(),
        },
        ensure_ascii=False,
    )

    raw_json, mode, model_used = await generate_structured_json(
        DAILY_PLAN_SYSTEM_PROMPT, user_payload
    )
    if raw_json:
        try:
            parsed = json.loads(raw_json)
            parsed["generation_mode"] = mode
            parsed["model_used"] = model_used
            parsed["language"] = profile.language
            parsed.setdefault("plan_id", str(uuid.uuid4())[:8])
            parsed.setdefault("generated_at", datetime.now(timezone.utc).isoformat())
            return DailyPlan.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            logger.warning("LLM DailyPlan schema validation failed (%s); falling back", type(exc).__name__)

    return build_grounded_plan(profile, aq)
