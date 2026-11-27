"""Conversational follow-up assistant grounded in user profile, live AQI, and medical safety."""

from __future__ import annotations

import json
import logging
import re

from pydantic import ValidationError

from backend.llm_client import generate_structured_json
from backend.prompts import (
    CHAT_SYSTEM_PROMPT,
    detect_medical_red_flag,
    get_chat_response_json_schema,
    medical_red_flag_prefix,
)
from backend.schemas import (
    ChatRequest,
    ChatResponse,
    ImpactExplainer,
    LanguageCode,
)

logger = logging.getLogger(__name__)


def _t(lang: LanguageCode, en: str, hi: str) -> str:
    return hi if lang == "hi" else en


def _est_note(lang: LanguageCode) -> str:
    return _t(
        lang,
        "Figures are research-based estimates and vary with local traffic and home sealing.",
        "ये आंकड़े शोध-आधारित अनुमान हैं और घर की स्थिति के अनुसार बदल सकते हैं।",
    )


def _reply_red_flag(lang: LanguageCode) -> ChatResponse:
    hi = lang == "hi"
    return ChatResponse(
        answer=medical_red_flag_prefix(lang)
        + _t(
            lang,
            "While waiting for medical help, move the person indoors into calm air, sit upright, and follow their prescribed emergency action plan.",
            "यदि संभव हो तो व्यक्ति को तुरंत साफ, बंद कमरे में आराम से बैठाएँ और डॉक्टर के बताए अनुसार ही बचाव दवा का उपयोग करें।",
        ),
        action_tips=[
            _t(lang, "Call emergency services (112/108 in India, 911 in US) immediately.", "तुरंत आपातकालीन नंबर (112 / 108) पर कॉल करें या नजदीकी अस्पताल जाएं।"),
            _t(lang, "Do not attempt outdoor travel on foot or two-wheeler if breathless.", "सांस फूलते समय पैदल या दोपहिया पर बाहर न जाएँ।"),
        ],
        why_it_matters=None,
        medical_red_flag_triggered=True,
        confidence="High",
        sources_cited=["WHO Emergency Airway Guidance", "GINA Asthma Red-Flag Signs"],
        generation_mode="grounded_fallback",
    )


def _reply_outdoor_activity(req: ChatRequest) -> ChatResponse:
    aq, p, lang = req.air_quality, req.profile, req.profile.language
    has_child_or_asthma = (
        any(c in p.health_conditions for c in ("asthma", "copd"))
        or any(a in p.age_groups for a in ("school_child", "infant_toddler"))
        or bool(re.search(r"\b([1-9]|1[0-5])\s*-?\s*year", req.question.lower()))
    )
    if aq.aqi >= 151 or (aq.aqi >= 101 and has_child_or_asthma):
        ans = _t(
            lang,
            f"With {aq.city}'s AQI at {aq.aqi} ({aq.aqi_band}, PM2.5 {aq.pm25_ugm3} µg/m³ — "
            f"about {aq.who_pm25_ratio}× the WHO 24-hour guideline), outdoor cycling or vigorous play is NOT recommended right now"
            + (" especially for a child or someone with sensitive airways." if has_child_or_asthma else ".")
            + " Active cycling increases breathing rate several-fold, pulling fine particles deeper into developing lungs. "
            "Instead, switch to indoor stretching, dance, or board games today, or wait for an afternoon window only if AQI drops below 150 for a short, gentle walk.",
            f"अभी {aq.city} का AQI {aq.aqi} ({aq.aqi_band_local}, PM2.5 {aq.pm25_ugm3} µg/m³ — WHO मानक से ~{aq.who_pm25_ratio}×) है। "
            "इस समय बाहर साइकिल चलाना या तेज खेलना सुरक्षित नहीं है, खासकर बच्चों और अस्थमा/संवेदनशील लोगों के लिए। "
            "तेज कसरत से सांस गहरी चलती है और धुएँ के कण फेफड़ों में अंदर तक जाते हैं। आज घर के अंदर खेलें या हल्की कसरत करें।",
        )
        why = ImpactExplainer(
            what_it_does=_t(lang, "Skipping vigorous outdoor cycling avoids multiplying the volume of polluted air inhaled per minute.", "बाहर तेज साइकिलिंग रोकने से प्रति मिनट फेफड़ों में जाने वाली प्रदूषित हवा की मात्रा कई गुना बढ़ने से रुकती है।"),
            estimated_effect=_t(lang, "Replacing 45 minutes of high-AQI cycling with indoor play cuts particle dose during that period by roughly 50–80%.", "उच्च AQI में 45 मिनट की साइकिलिंग की जगह घर के अंदर खेलने से उस समय के कणों का असर लगभग 50–80% कम होता है।"),
            confidence="High",
            estimate_note=_est_note(lang),
            who_benefits_most=_t(lang, "Children (developing lungs) and anyone with asthma/allergies", "बच्चे (बढ़ते फेफड़े) और अस्थमा/एलर्जी वाले लोग"),
            effort_and_cost=_t(lang, "Schedule swap · Free (₹0 / $0)", "गतिविधि बदलाव · मुफ्त (₹0)"),
            source_citation="WHO 2021 AQG; EPA Particle Pollution & Children's Activity Guide",
        )
        tips = [
            _t(lang, "Choose indoor balance games, stretching, or hallway activities today.", "आज घर के अंदर योग, स्ट्रेचिंग या इंडोर खेल चुनें।"),
            _t(lang, "Note: N95 masks are not designed for heavy cycling exertion and never fit children under 2.", "ध्यान दें: भारी साइकिलिंग के समय मास्क से सांस लेना कठिन हो सकता है और 2 साल से छोटे बच्चों को मास्क नहीं पहनाना चाहिए।"),
        ]
    else:
        ans = _t(
            lang,
            f"At AQI {aq.aqi} ({aq.aqi_band}), gentle cycling or outdoor play is generally fine for most people, though keep it to mid-afternoon (away from busy traffic roads) and pause if anyone with asthma coughs or wheezes.",
            f"AQI {aq.aqi} ({aq.aqi_band_local}) पर मुख्य सड़कों से दूर पार्कों में हल्की साइकिलिंग या खेल ठीक है, बशर्ते अस्थमा होने पर खांसी/सांस फूलने पर तुरंत रुकें।",
        )
        why = ImpactExplainer(
            what_it_does=_t(lang, "Riding away from traffic tailpipes keeps peak soot exposure low while preserving healthy outdoor activity.", "ट्रैफिक से दूर पार्क में खेलने से धुएँ से बचाव के साथ शारीरिक सक्रियता बनी रहती है।"),
            estimated_effect=_t(lang, "Picking parks or side lanes over main roads lowers personal PM2.5 exposure by roughly 15–30%.", "मुख्य सड़क की जगह पार्क में खेलने से PM2.5 संपर्क लगभग 15–30% कम रहता है।"),
            confidence="Medium",
            estimate_note=_est_note(lang),
            who_benefits_most=_t(lang, "Children and adults exercising outdoors", "बच्चे और बाहर कसरत करने वाले"),
            effort_and_cost=_t(lang, "Route choice · Free", "स्थान चयन · मुफ्त"),
            source_citation="EPA Outdoor Activity Guidance",
        )
        tips = [_t(lang, "Carry water and rescue inhaler if anyone has asthma.", "पानी साथ रखें और अस्थमा होने पर इनहेलर पास रखें।")]

    return ChatResponse(
        answer=ans,
        action_tips=tips,
        why_it_matters=why,
        medical_red_flag_triggered=False,
        confidence="High",
        sources_cited=["WHO 2021 AQG", "US EPA Air Quality Guide for Particle Pollution"],
        generation_mode="grounded_fallback",
    )


def _reply_indoor_or_plants(req: ChatRequest) -> ChatResponse:
    aq, lang = req.air_quality, req.profile.language
    q_lower = req.question.lower()
    if "plant" in q_lower or "पौध" in q_lower:
        return ChatResponse(
            answer=_t(
                lang,
                "Indoor plants are lovely for greenery and comfort, but they are only a minor aid—NOT a fix for smog or PM2.5. Real homes have too much air exchange for plants to clean fine soot. Focus first on free window timing, damp-towel gap sealing, and wet mopping, or a DIY box-fan filter if budget allows.",
                "घर के पौधे हरियाली और मन के सुकून के लिए अच्छे हैं, पर वे स्मॉग या PM2.5 का इलाज नहीं हैं। असली घरों में वे हवा से बहुत कम कण साफ कर पाते हैं। पहले खिड़की बंद रखने के समय, गीले पोंछे या कम खर्चे वाले DIY फैन-फिल्टर पर ध्यान दें।",
            ),
            action_tips=[_t(lang, "Use free window timing + wet mopping daily.", "रोज़ खिड़की समय-निर्धारण और गीला पोंछा अपनाएँ।")],
            why_it_matters=ImpactExplainer(
                what_it_does=_t(lang, "Clarifies where real exposure reduction comes from so families don't rely on plants alone during severe smog.", "सही जानकारी से परिवार केवल पौधों पर निर्भर रहने के बजाय कारगर मुफ्त उपाय अपना सकते हैं।"),
                estimated_effect=_t(lang, "Normal houseplants remove <1–5% of airborne PM2.5 indoors, whereas sealing + wet mopping or a DIY fan filter cuts PM2.5 by 25–65%.", "सामान्य पौधे कमरे में <1–5% PM2.5 ही घटाते हैं, जबकि सीलिंग/गीला पोंछा या DIY फिल्टर 25–65% तक असर दिखा सकते हैं।"),
                confidence="High",
                estimate_note=_est_note(lang),
                who_benefits_most=_t(lang, "All households planning low-cost indoor steps", "सभी परिवार"),
                effort_and_cost=_t(lang, "Free information · Saves wasted spending", "मुफ्त जानकारी"),
                source_citation="Cummings & Waring (2020), JESEE; Harvard Healthy Buildings",
            ),
            medical_red_flag_triggered=False,
            confidence="Medium",
            sources_cited=["Cummings & Waring (2020)", "Harvard Healthy Buildings"],
            generation_mode="grounded_fallback",
        )
    return ChatResponse(
        answer=_t(
            lang,
            f"With AQI at {aq.aqi} and {aq.inversion_risk} winter inversion risk in {aq.city}, keep outer windows shut during morning (06:00–10:30) and evening/night (after 17:30). Open opposite windows briefly for 15–20 minutes in the afternoon (around 13:30–15:30) only to clear cooking steam and stale CO2, then close them back up.",
            f"{aq.city} में AQI {aq.aqi} और {aq.inversion_risk} इन्वर्जन जोखिम के कारण सुबह (06:00–10:30) व शाम 17:30 के बाद खिड़कियाँ बंद रखें। दोपहर 13:30–15:30 के बीच केवल 15–20 मिनट के लिए खिड़की खोलकर घर की बासी हवा व रसोई की भाप बाहर निकालें।",
        ),
        action_tips=[_t(lang, "Always run the kitchen exhaust or open only the kitchen window while frying.", "तलते या तड़का लगाते समय किचन एग्जॉस्ट चलाएँ या सिर्फ रसोई की खिड़की थोड़ी खोलें।")],
        why_it_matters=ImpactExplainer(
            what_it_does=_t(lang, "Timing ventilation around afternoon thermal mixing refreshes indoor air when outdoor smog concentration is lowest.", "दोपहर में हवा फैलने के समय वेंटिलेशन करने से घर की बासी गैसें निकलती हैं और बाहर का भारी धुआँ अंदर नहीं आता।"),
            estimated_effect=_t(lang, "Closing windows during inversion peaks keeps indoor PM2.5 roughly 25–45% lower than outdoor air.", "पीक समय में खिड़कियाँ बंद रखने से घर के अंदर PM2.5 बाहर से लगभग 25–45% कम रह सकता है।"),
            confidence="Medium",
            estimate_note=_est_note(lang),
            who_benefits_most=_t(lang, "Everyone indoors, especially elders and children", "बुजुर्ग, बच्चे व घर में रहने वाले सदस्य"),
            effort_and_cost=_t(lang, "2 min · Free", "2 मिनट · मुफ्त"),
            source_citation="EPA Indoor Air Quality Guide",
        ),
        medical_red_flag_triggered=False,
        confidence="Medium",
        sources_cited=["US EPA Indoor Air Quality Guide", "ASHRAE Residential Ventilation"],
        generation_mode="grounded_fallback",
    )


def _reply_mask_commute(req: ChatRequest) -> ChatResponse:
    aq, lang = req.air_quality, req.profile.language
    return ChatResponse(
        answer=_t(
            lang,
            f"At AQI {aq.aqi} ({aq.aqi_band}), cloth and blue surgical masks let fine PM2.5 particles pass right through gaps and weave. Use a snug N95, FFP2, or KN95 respirator during your commute, pinching the metal nose strip tightly so your glasses don't fog and air doesn't leak around your cheeks.",
            f"AQI {aq.aqi} पर कपड़े और नीले सर्जिकल मास्क बारीक PM2.5 को नहीं रोक पाते। सफर में अच्छी तरह फिट होने वाला N95 या FFP2 मास्क पहनें और नाक की पट्टी को कसकर दबाएँ ताकि किनारों से हवा न जाए।",
        ),
        action_tips=[_t(lang, "Reuse a dry N95 for ~5–7 commute days if stored in a paper bag, never wash it with water.", "सूखे N95 को पेपर बैग में रखकर 5-7 दिन उपयोग किया जा सकता है; इसे पानी से न धोएँ।")],
        why_it_matters=ImpactExplainer(
            what_it_does=_t(lang, "A tight edge seal forces inhaled air through charged N95 fibers instead of leaking through side gaps.", "अच्छी सील होने से सांस की सारी हवा मास्क के फिल्टर से होकर जाती है, किनारों से लीक नहीं होती।"),
            estimated_effect=_t(lang, "Well-fitted N95/FFP2 filters 90–95%+ of PM2.5, compared to ~10–30% for loose cloth masks.", "सही फिट N95 मास्क 90–95%+ तक PM2.5 रोकता है, जबकि ढीला कपड़ा केवल ~10–30% रोक पाता है।"),
            confidence="High",
            estimate_note=_est_note(lang),
            who_benefits_most=_t(lang, "Commuters and outdoor workers (not for children under 2)", "यात्री व बाहर काम करने वाले (2 साल से छोटे बच्चों के लिए नहीं)"),
            effort_and_cost=_t(lang, "30 sec fit check · ~₹50–₹120 per mask", "30 सेकंड · ~₹50–₹120 प्रति मास्क"),
            source_citation="NIOSH / BIS N95 & FFP2 Standards",
        ),
        medical_red_flag_triggered=False,
        confidence="High",
        sources_cited=["NIOSH / BIS IS 9473 Standards"],
        generation_mode="grounded_fallback",
    )


def _reply_default(req: ChatRequest) -> ChatResponse:
    aq, p, lang = req.air_quality, req.profile, req.profile.language
    return ChatResponse(
        answer=_t(
            lang,
            f"Based on your profile in {aq.city} (AQI {aq.aqi} — {aq.aqi_band}, main pollutant {aq.main_pollutant}, "
            f"PM2.5 {aq.pm25_ugm3} µg/m³, wind {aq.wind_kmh} km/h) and your '{p.budget_level}' budget and '{p.commute_mode}' commute: "
            "focus first on free high-impact habits today — keep outer windows shut during morning/evening peaks, wet-mop instead of dry sweeping, "
            "avoid indoor incense/coils or open burning, and wear a fitted N95/FFP2 when commuting. "
            "If you'd like specific advice about outdoor timing, school runs, cooking smoke, or a room filter, ask me right here!",
            f"आपके शहर {aq.city} के लाइव AQI {aq.aqi} ({aq.aqi_band_local}, PM2.5 {aq.pm25_ugm3} µg/m³, हवा {aq.wind_kmh} km/h) "
            f"और आपकी '{p.budget_level}' बजट व '{p.commute_mode}' दिनचर्या के आधार पर आज के सबसे असरदार मुफ्त कदम हैं: "
            "सुबह-शाम खिड़कियाँ बंद रखें, सूखी झाड़ू की जगह गीला पोंछा लगाएँ, घर में अगरबत्ती/कॉइल न जलाएँ और बाहर N95 मास्क पहनें। "
            "आप बच्चों के खेलने, खाना पकाने के धुएँ या खिड़की खोलने के समय के बारे में सीधे पूछ सकते हैं।",
        ),
        action_tips=[
            _t(lang, "Check the 'Top 3 priorities' on your Daily Plan tab for today's exact windows.", "आज के सटीक समय के लिए अपने डेली प्लान की 'शीर्ष 3 प्राथमिकताएँ' देखें।"),
            _t(lang, "Seek medical care promptly if anyone experiences chest pain or severe shortness of breath.", "सीने में दर्द या गंभीर सांस फूलने पर तुरंत डॉक्टर से मिलें।"),
        ],
        why_it_matters=ImpactExplainer(
            what_it_does=_t(lang, "Combining peak-hour sheltering with zero indoor smoke keeps household lung exposure noticeably lower.", "पीक समय में अंदर रहने और घर में धुआँ न करने से पूरे परिवार के फेफड़ों का बोझ कम होता है।"),
            estimated_effect=_t(lang, "Stacking these free daily habits can cut personal PM2.5 exposure by roughly 30–55%.", "इन मुफ्त आदतों को साथ अपनाने से PM2.5 संपर्क लगभग 30–55% तक कम हो सकता है।"),
            confidence="Medium",
            estimate_note=_est_note(lang),
            who_benefits_most=_t(lang, "Children, older adults, and sensitive household members", "बच्चे, बुजुर्ग और संवेदनशील सदस्य"),
            effort_and_cost=_t(lang, "Daily habit · Free (₹0 / $0)", "रोज़मर्रा की आदत · मुफ्त (₹0)"),
            source_citation="WHO 2021 AQG; US EPA Indoor Air Quality Guide",
        ),
        medical_red_flag_triggered=False,
        confidence="Medium",
        sources_cited=["WHO 2021 AQG", "US EPA & India CPCB AQI Bands"],
        generation_mode="grounded_fallback",
    )


def _build_grounded_chat_reply(req: ChatRequest) -> ChatResponse:
    """Route follow-up questions to focused topic handlers."""
    if detect_medical_red_flag(req.question):
        return _reply_red_flag(req.profile.language)

    q_lower = req.question.lower()
    routes = (
        (("cycle", "cycling", "play", "walk", "run", "jog", "exercise", "outside", "park", "स्कूल", "खेल", "साइकिल", "टहल"), _reply_outdoor_activity),
        (("window", "ventilation", "open", "airing", "fan", "ac", "purifier", "plant", "खिड़की", "पौध", "प्यूरीफायर"), _reply_indoor_or_plants),
        (("mask", "n95", "ffp2", "cloth", "surgical", "commute", "bus", "metro", "मास्क", "सफर"), _reply_mask_commute),
    )
    for keywords, handler in routes:
        if any(word in q_lower for word in keywords):
            return handler(req)
    return _reply_default(req)


async def generate_chat_reply(req: ChatRequest) -> ChatResponse:
    """Answer conversational follow-up using LLM JSON output with red-flag safety and fallback."""
    red_flag = detect_medical_red_flag(req.question)
    payload = json.dumps(
        {
            "requested_language": req.profile.language,
            "medical_red_flag_precheck": red_flag,
            "household_profile": req.profile.model_dump(),
            "live_air_quality": req.air_quality.model_dump(),
            "latest_plan_summary": (
                {
                    "best_outdoor_window": req.latest_plan.timeline.best_outdoor_window,
                    "top_3_titles": [p.title for p in req.latest_plan.top_3_priorities],
                }
                if req.latest_plan
                else None
            ),
            "recent_history": [h.model_dump() for h in req.history[-6:]],
            "user_question": req.question,
            "json_schema": get_chat_response_json_schema(),
        },
        ensure_ascii=False,
    )

    raw_json, mode, _ = await generate_structured_json(CHAT_SYSTEM_PROMPT, payload)
    if raw_json:
        try:
            parsed = json.loads(raw_json)
            parsed["generation_mode"] = mode
            resp = ChatResponse.model_validate(parsed)
            if red_flag and not resp.medical_red_flag_triggered:
                resp.medical_red_flag_triggered = True
                resp.answer = medical_red_flag_prefix(req.profile.language) + resp.answer
            return resp
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            logger.warning("LLM ChatResponse validation failed (%s); falling back", type(exc).__name__)

    return _build_grounded_chat_reply(req)
