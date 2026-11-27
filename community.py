"""Community action checklist, school/workplace advisory templates, and shareable summary."""

from __future__ import annotations

from backend.schemas import (
    AirQualityContext,
    CommunityActionItem,
    CommunityKitResponse,
    ImpactExplainer,
    LanguageCode,
)


def build_community_kit(aq: AirQualityContext, language: LanguageCode = "en") -> CommunityKitResponse:
    """Generate a neighborhood checklist and copy-ready advisories grounded in live AQI."""
    hi = language == "hi"
    est_note = (
        "अनुमान स्थानीय पालन और स्रोतों के आधार पर बदलते हैं।"
        if hi
        else "Figures are estimates and vary with neighborhood participation and weather."
    )

    checklist = [
        CommunityActionItem(
            id="comm-no-leaf-burning",
            title="Stop open leaf, garden waste & guard-bonfire burning"
            if not hi
            else "खुले में पत्तियाँ, कचरा और अलाव जलाना बंद करवाएँ",
            description="Ask RWA guards and sweepers to bag dry leaves for composting or municipal collection instead of burning them during morning/night shifts."
            if not hi
            else "RWA गार्ड और सफाईकर्मियों से अनुरोध करें कि सूखी पत्तियाँ व कचरा जलाने के बजाय खाद या गाड़ी में डालें।",
            audience="RWA / Street / Apartment Complex" if not hi else "RWA / मोहल्ला / सोसाइटी",
            effort_and_cost="15 min notice · Free (₹0 / $0)" if not hi else "15 मिनट सूचना · मुफ्त (₹0)",
            why_it_matters=ImpactExplainer(
                what_it_does="Stopping open smoldering fires eliminates dense ground-level smoke plumes trapped by cold night air."
                if not hi
                else "खुले में आग न जलाने से रात और सुबह की ठंडी हवा में फंसने वाला घना धुआँ तुरंत रुकता है।",
                estimated_effect="Prevents localized spikes of 100–300+ µg/m³ PM2.5 near ground-floor windows and playgrounds."
                if not hi
                else "आसपास के घरों और खेल के मैदानों में 100–300+ µg/m³ तक का अचानक धुआँ रुकता है।",
                confidence="High",
                estimate_note=est_note,
                who_benefits_most="Night guards, ground-floor families, children, older adults"
                if not hi
                else "रात्रि गार्ड, निचली मंजिल के परिवार, बच्चे और बुजुर्ग",
                effort_and_cost="15 min · Free" if not hi else "15 मिनट · मुफ्त",
                source_citation="CPCB Winter Action Plan; UNEP Open Burning Brief",
            ),
        ),
        CommunityActionItem(
            id="comm-water-sprinkle-sweep",
            title="Wet-sweep parking lots & dusty construction piles"
            if not hi
            else "पार्किंग की धुलाई और निर्माण रेत/धूल को ढककर रखें",
            description="Cover any building sand/cement piles with tarpaulin sheets and lightly sprinkle recycled water before morning sweeping."
            if not hi
            else "निर्माण सामग्री (रेत/सीमेंट) को तिरपाल से ढकें और सुबह झाड़ू से पहले हल्का पानी छिड़कें।",
            audience="RWA Maintenance & Local Builders" if not hi else "सोसाइटी रखरखाव व स्थानीय निर्माण कार्य",
            effort_and_cost="20 min/day · Low/Free (recycled water)"
            if not hi
            else "20 मिनट/दिन · कम खर्च (रीसायकल पानी)",
            why_it_matters=ImpactExplainer(
                what_it_does="Covering loose sand and dampening dust keeps coarse PM10 and road grit from blowing across sidewalks."
                if not hi
                else "खुली रेत ढकने और हल्के छिड़काव से हवा में उड़ने वाली धूल (PM10) सड़क पर नहीं फैलती।",
                estimated_effect="Covering piles and wet sweeping cuts localized fugitive road/construction dust by roughly 40–70%."
                if not hi
                else "निर्माण सामग्री ढकने व गीली सफाई से स्थानीय धूल लगभग 40–70% कम हो सकती है।",
                confidence="Medium",
                estimate_note=est_note,
                who_benefits_most="Walkers, school bus stops, shopkeepers"
                if not hi
                else "पैदल चलने वाले, स्कूल बस स्टॉप के बच्चे, दुकानदार",
                effort_and_cost="20 min · Low cost" if not hi else "20 मिनट · कम खर्च",
                source_citation="CPCB Dust Mitigation Guidelines",
            ),
        ),
        CommunityActionItem(
            id="comm-no-idling-gate",
            title="Create a 'No-Idling' zone at school gates & society pickup points"
            if not hi
            else "स्कूल गेट और सोसाइटी पिकअप पर 'इंजन बंद (No-Idling)' नियम बनाएँ",
            description="Put up a simple cardboard/printed sign reminding school vans and cars to switch off engines while waiting more than 30 seconds."
            if not hi
            else "स्कूल गेट या सोसाइटी के बाहर 30 सेकंड से ज्यादा रुकने पर इंजन बंद रखने का साधारण बोर्ड लगाएँ।",
            audience="Schools & Parent Groups" if not hi else "स्कूल और अभिभावक समूह",
            effort_and_cost="10 min sign · Free (saves fuel)"
            if not hi
            else "10 मिनट · मुफ्त (डीजल/पेट्रोल की बचत)",
            why_it_matters=ImpactExplainer(
                what_it_does="Turning off idling engines stops concentrated exhaust at child breathing height during drop-off queues."
                if not hi
                else "खड़ी गाड़ियों के इंजन बंद रहने से बच्चों की ऊँचाई पर जमा होने वाला धुआँ तुरंत घटता है।",
                estimated_effect="No-idling school zones cut peak gate-side soot and NO2 concentrations by roughly 20–40%."
                if not hi
                else "नो-आइडलिंग ज़ोन से स्कूल गेट पर ताज़ा धुएँ में लगभग 20–40% कमी आ सकती है।",
                confidence="High",
                estimate_note=est_note,
                who_benefits_most="Schoolchildren, teachers, crossing guards"
                if not hi
                else "स्कूली बच्चे, शिक्षक और गेट गार्ड",
                effort_and_cost="10 min · Free" if not hi else "10 मिनट · मुफ्त",
                source_citation="EPA Idle-Free Schools Toolkit",
            ),
        ),
        CommunityActionItem(
            id="comm-guard-masks",
            title="Provide 2 reusable N95 masks each to guards, cleaners & delivery staff"
            if not hi
            else "गार्ड, सफाईकर्मियों और डिलीवरी स्टाफ को 2-2 N95 मास्क उपलब्ध कराएँ",
            description="Outdoor workers breathe winter smog for 8–12 hours straight; a small shared RWA pool makes N95 masks affordable for everyone."
            if not hi
            else "बाहर काम करने वाले लोग 8-12 घंटे धुएँ में रहते हैं; सोसाइटी मिलकर उन्हें सही N95 मास्क दे सकती है।",
            audience="Neighborhood / Office / RWA" if not hi else "मोहल्ला / ऑफिस / RWA",
            effort_and_cost="~₹100–₹150 per person ($1.50)" if not hi else "~₹100–₹150 प्रति व्यक्ति",
            why_it_matters=ImpactExplainer(
                what_it_does="Proper respirators cut daily particle inhalation for workers who cannot stay indoors."
                if not hi
                else "जो कामगार घर के अंदर नहीं रह सकते, उनके लिए N95 मास्क ही फेफड़ों की सीधी सुरक्षा है।",
                estimated_effect="Well-fitted N95/FFP2 masks cut inhaled PM2.5 by roughly 80–95% during outdoor shifts."
                if not hi
                else "सही फिट N95 मास्क बाहर ड्यूटी के दौरान सांस में जाने वाला PM2.5 लगभग 80–95% घटा सकता है।",
                confidence="High",
                estimate_note=est_note,
                who_benefits_most="Security guards, sweepers, street vendors"
                if not hi
                else "सिक्योरिटी गार्ड, सफाईकर्मी, ठेले वाले",
                effort_and_cost="~₹120/person" if not hi else "~₹120 प्रति व्यक्ति",
                source_citation="NIOSH / WHO Occupational Exposure Guidance",
            ),
        ),
    ]

    if hi:
        school_tpl = (
            f"स्कूल स्वास्थ्य सूचना ({aq.city}) — आज का AQI: {aq.aqi} ({aq.aqi_band_local})\n"
            f"मुख्य प्रदूषक: {aq.main_pollutant} (PM2.5: {aq.pm25_ugm3} µg/m³)\n\n"
            "प्रिय अभिभावक एवं शिक्षकगण,\n"
            "आज हवा की गुणवत्ता को देखते हुए स्कूल द्वारा निम्नलिखित एहतियात अपनाए जा रहे हैं:\n"
            "1. सुबह की प्रार्थना और पीटी/खेल की कक्षाएँ बंद हॉल या कक्षा के अंदर होंगी।\n"
            "2. अस्थमा या सांस की संवेदनशीलता वाले बच्चों के पास उनकी निर्धारित दवा/इनहेलर रखने का अनुरोध है।\n"
            "3. स्कूल गेट पर बसों और कारों से 'इंजन बंद' (No-Idling) रखने का अनुरोध है।\n"
            "4. आने-जाने के समय N95/FFP2 मास्क (2 वर्ष से बड़े बच्चों के लिए) पहनने की सलाह दी जाती है।\n"
            "स्रोत: WHO 2021 एवं CPCB/EPA AQI दिशानिर्देश।"
        )
        workplace_tpl = (
            f"कार्यस्थल स्वच्छ हवा परामर्श ({aq.city}) — AQI: {aq.aqi} ({aq.aqi_band})\n"
            "1. बाहरी स्टाफ (गार्ड/मेंटेनेंस) को N95 मास्क और साफ पानी के ब्रेक दें।\n"
            "2. संवेदनशील कर्मचारियों (अस्थमा/गर्भावस्था/हृदय रोग) को संभव हो तो रिमोट कार्य या फ्लेक्सिबल समय दें।\n"
            "3. परिसर में कचरा या सूखी पत्तियाँ जलाना पूर्णतः वर्जित रखें और पार्किंग में गीली सफाई करें।"
        )
        wa_summary = (
            f"🌿 CleanAir Companion अलर्ट ({aq.city}): आज का AQI {aq.aqi} ({aq.aqi_band_local}) | PM2.5: {aq.pm25_ugm3} µg/m³.\n"
            "✅ आज के 3 आसान मुफ्त कदम: (1) सुबह-शाम खिड़कियाँ बंद रखें; (2) सूखी झाड़ू की जगह गीला पोंछा लगाएँ; "
            "(3) कचरा/पत्तियाँ या अगरबत्ती न जलाएँ और बाहर N95 मास्क पहनें।"
        )
    else:
        school_tpl = (
            f"SCHOOL AIR QUALITY ADVISORY ({aq.city}) — Today's AQI: {aq.aqi} ({aq.aqi_band})\n"
            f"Main Pollutant: {aq.main_pollutant} (PM2.5: {aq.pm25_ugm3} µg/m³ | {aq.who_pm25_ratio}× WHO 24h guideline)\n\n"
            "Dear Parents & Staff,\n"
            "Because air quality today may affect children's lungs, our school is taking these precautions:\n"
            "1. Morning assembly and vigorous outdoor PE/sports are moved indoors today.\n"
            "2. Please ensure children with asthma carry their prescribed rescue inhaler and notify the nurse/teacher.\n"
            "3. Drivers & parents: please switch off vehicle engines at the gate (No-Idling zone).\n"
            "4. Snug N95/FFP2 masks are recommended for older students during bus stops/walks.\n"
            "Grounded in WHO 2021 & US EPA / India CPCB school air quality guidance."
        )
        workplace_tpl = (
            f"WORKPLACE CLEAN AIR NOTICE ({aq.city}) — Today's AQI: {aq.aqi} ({aq.aqi_band})\n"
            "1. Provide N95/FFP2 masks and indoor rest breaks to outdoor security, grounds, and delivery staff.\n"
            "2. Offer flexible hours or remote work where feasible for employees with asthma, COPD, heart risk, or pregnancy.\n"
            "3. Enforce zero open burning on premises, wet-mop corridors, and set HVAC/AC air intakes carefully."
        )
        wa_summary = (
            f"CleanAir Alert ({aq.city}): Today's AQI is {aq.aqi} ({aq.aqi_band}), PM2.5 {aq.pm25_ugm3} µg/m³.\n"
            "3 Free Steps Today: 1) Keep windows shut 6-10:30 AM & after 5:30 PM; 2) Wet mop instead of dry sweeping; "
            "3) Wear a snug N95 outside & skip burning leaves/incense."
        )

    return CommunityKitResponse(
        city=aq.city,
        aqi=aq.aqi,
        aqi_band=aq.aqi_band,
        language=language,
        neighborhood_checklist=checklist,
        school_advisory_template=school_tpl,
        workplace_advisory_template=workplace_tpl,
        whatsapp_share_summary=wa_summary,
    )
