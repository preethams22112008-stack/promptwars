/* Browser-side static engine for GitHub Pages / static hosting (mirrors FastAPI backend) */
(function () {
  const CITY_PRESETS = {
    delhi: [28.6139, 77.209, 285],
    "new delhi": [28.6139, 77.209, 285],
    noida: [28.5355, 77.391, 270],
    gurugram: [28.4595, 77.0266, 260],
    gurgaon: [28.4595, 77.0266, 260],
    mumbai: [19.076, 72.8777, 132],
    bengaluru: [12.9716, 77.5946, 84],
    bangalore: [12.9716, 77.5946, 84],
    kolkata: [22.5726, 88.3639, 178],
    lucknow: [26.8467, 80.9462, 235],
    london: [51.5072, -0.1276, 48]
  };

  function pm25ToAqi(pm25) {
    const c = Math.max(0, Math.round(pm25 * 10) / 10);
    const bps = [
      [0.0, 9.0, 0, 50],
      [9.1, 35.4, 51, 100],
      [35.5, 55.4, 101, 150],
      [55.5, 125.4, 151, 200],
      [125.5, 225.4, 201, 300],
      [225.5, 325.4, 301, 400],
      [325.5, 500.4, 401, 500]
    ];
    for (const [cl, ch, il, ih] of bps) {
      if (c <= ch) return Math.round(((ih - il) / (ch - cl)) * (c - cl) + il);
    }
    return 500;
  }

  function classifyBand(aqi, lang) {
    const hi = lang === "hi";
    if (aqi <= 50) return ["Good", hi ? "अच्छी (Good)" : "Good (CPCB: Good)", "good", hi ? "हवा साफ है। बाहर टहलने और वेंटिलेशन के लिए सुरक्षित समय है।" : "Air is clean. Safe for outdoor play, exercise, and opening windows."];
    if (aqi <= 100) return ["Moderate", hi ? "मध्यम (Moderate)" : "Moderate (CPCB: Satisfactory)", "moderate", hi ? "ज्यादातर लोगों के लिए ठीक है, संवेदनशील लोगों को हल्की सावधानी रखनी चाहिए।" : "Acceptable for most; sensitive groups should pace heavy outdoor exercise."];
    if (aqi <= 150) return ["Unhealthy for Sensitive Groups", hi ? "संवेदनशील लोगों के लिए अस्वस्थ" : "Unhealthy for Sensitive Groups", "usg", hi ? "बच्चों, बुजुर्गों और अस्थमा मरीजों को बाहर भारी गतिविधि कम करनी चाहिए।" : "Children, seniors, and people with asthma should cut back long outdoor exertion."];
    if (aqi <= 200) return ["Unhealthy", hi ? "अस्वस्थ (Poor)" : "Unhealthy (CPCB: Poor)", "unhealthy", hi ? "बाहर कम निकलें, N95/FFP2 मास्क पहनें और खिड़कियाँ बंद रखें।" : "Everyone may feel throat irritation. Move exercise indoors and wear a snug N95/FFP2 outside."];
    if (aqi <= 300) return ["Very Unhealthy", hi ? "बहुत अस्वस्थ (Very Poor)" : "Very Unhealthy (CPCB: Very Poor)", "very_unhealthy", hi ? "सर्दियों का स्मॉग गहरा है। बच्चों व बुजुर्गों को अंदर रखें और बाहर N95 पहनें।" : "Winter smog is thick. Keep children and sensitive members indoors during peaks and use an N95/FFP2 outside."];
    return ["Hazardous", hi ? "खतरनाक (Severe)" : "Hazardous (CPCB: Severe)", "hazardous", hi ? "हवा गंभीर रूप से प्रदूषित है। अनावश्यक बाहर जाना टालें।" : "Health warning: avoid non-essential outdoor trips and seal indoor gaps."];
  }

  function degToDir(deg) {
    if (deg == null) return "NW";
    const dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
    return dirs[Math.round(((deg % 360) / 45)) % 8];
  }

  function fallbackAq(city, neighborhood, lat, lon, lang) {
    const preset = CITY_PRESETS[(city || "").trim().toLowerCase()];
    const aqi = preset ? preset[2] : 210;
    const pm25 = Math.round(aqi * 0.52 * 10) / 10;
    const pm10 = Math.round(pm25 * 1.65 * 10) / 10;
    const [band, local, token, meaning] = classifyBand(aqi, lang);
    return {
      city,
      neighborhood: neighborhood || null,
      latitude: lat || (preset ? preset[0] : 28.6139),
      longitude: lon || (preset ? preset[1] : 77.209),
      aqi,
      aqi_band: band,
      aqi_band_local: local,
      band_meaning: meaning,
      color_token: token,
      main_pollutant: "PM2.5",
      pm25_ugm3: pm25,
      pm10_ugm3: pm10,
      who_pm25_ratio: Math.round((pm25 / 15) * 10) / 10,
      temperature_c: 14.0,
      humidity_pct: 72,
      wind_kmh: 5.5,
      wind_direction: "NW",
      inversion_risk: "High",
      hourly_outlook: [
        { time: "07:00", pm25: Math.round(pm25 * 1.2), aqi: Math.min(480, Math.round(aqi * 1.12)) },
        { time: "10:00", pm25: pm25, aqi },
        { time: "14:00", pm25: Math.round(pm25 * 0.74 * 10) / 10, aqi: Math.max(55, Math.round(aqi * 0.78)) },
        { time: "19:00", pm25: Math.round(pm25 * 1.18 * 10) / 10, aqi: Math.min(480, Math.round(aqi * 1.1)) }
      ],
      source: "Safe Winter Smog Estimate (Static Mode)",
      is_fallback: true
    };
  }

  async function fetchLiveAirQuality(city, neighborhood, lat, lon, lang) {
    let resolvedCity = (city || "Delhi").trim();
    let rLat = lat;
    let rLon = lon;
    try {
      if (rLat == null || rLon == null) {
        const geoRes = await fetch(
          `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(resolvedCity)}&count=1&language=en&format=json`
        );
        if (geoRes.ok) {
          const geo = await geoRes.json();
          if (geo.results && geo.results.length) {
            resolvedCity = geo.results[0].name || resolvedCity;
            rLat = geo.results[0].latitude;
            rLon = geo.results[0].longitude;
          }
        }
      }
      if (rLat == null || rLon == null) {
        const preset = CITY_PRESETS[resolvedCity.toLowerCase()];
        rLat = preset ? preset[0] : 28.6139;
        rLon = preset ? preset[1] : 77.209;
      }

      const [aqRes, wxRes] = await Promise.all([
        fetch(`https://air-quality-api.open-meteo.com/v1/air-quality?latitude=${rLat}&longitude=${rLon}&current=pm10,pm2_5,us_aqi&hourly=pm2_5,us_aqi&forecast_days=1&timezone=auto`),
        fetch(`https://api.open-meteo.com/v1/forecast?latitude=${rLat}&longitude=${rLon}&current=temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m&timezone=auto`)
      ]);
      if (!aqRes.ok || !wxRes.ok) return fallbackAq(resolvedCity, neighborhood, rLat, rLon, lang);
      const aqData = await aqRes.json();
      const wxData = await wxRes.json();
      const curAq = aqData.current || {};
      const curWx = wxData.current || {};
      const pm25 = Number(curAq.pm2_5 || 0);
      const pm10 = Number(curAq.pm10 || 0);
      const aqi = Math.max(Number(curAq.us_aqi || 0), pm25ToAqi(pm25));
      const temp = Number(curWx.temperature_2m ?? 18);
      const hum = Number(curWx.relative_humidity_2m ?? 60);
      const wind = Number(curWx.wind_speed_10m ?? 7);
      const windDir = degToDir(curWx.wind_direction_10m);
      const [band, local, token, meaning] = classifyBand(aqi, lang);
      const hourly = [];
      const times = (aqData.hourly && aqData.hourly.time) || [];
      const pms = (aqData.hourly && aqData.hourly.pm2_5) || [];
      const aqis = (aqData.hourly && aqData.hourly.us_aqi) || [];
      for (const idx of [6, 9, 13, 16, 19, 22]) {
        if (idx < times.length) {
          const pv = Number(pms[idx] ?? pm25);
          hourly.push({
            time: times[idx].split("T").pop().slice(0, 5),
            pm25: Math.round(pv * 10) / 10,
            aqi: Number(aqis[idx] ?? pm25ToAqi(pv))
          });
        }
      }
      return {
        city: resolvedCity,
        neighborhood: neighborhood || null,
        latitude: rLat,
        longitude: rLon,
        aqi,
        aqi_band: band,
        aqi_band_local: local,
        band_meaning: meaning,
        color_token: token,
        main_pollutant: pm25 >= pm10 * 0.5 ? "PM2.5" : "PM10",
        pm25_ugm3: Math.round(pm25 * 10) / 10,
        pm10_ugm3: Math.round(pm10 * 10) / 10,
        who_pm25_ratio: pm25 > 0 ? Math.round((pm25 / 15) * 10) / 10 : 0,
        temperature_c: Math.round(temp * 10) / 10,
        humidity_pct: Math.round(hum),
        wind_kmh: Math.round(wind * 10) / 10,
        wind_direction: windDir,
        inversion_risk: wind < 8 && temp <= 20 && hum >= 55 ? "High" : (wind < 13 && temp <= 24 ? "Moderate" : "Low"),
        hourly_outlook: hourly,
        source: "Open-Meteo Air Quality & Weather (Live Browser Fetch)",
        is_fallback: false
      };
    } catch (_) {
      return fallbackAq(resolvedCity, neighborhood, rLat, rLon, lang);
    }
  }

  function item(id, title, action, cost_tier, category, what, effect, conf, who, effort, src, time_window = null) {
    return {
      id,
      title,
      action,
      time_window,
      cost_tier,
      category,
      why_it_matters: {
        what_it_does: what,
        estimated_effect: effect,
        confidence: conf,
        estimate_note: "Figures are research-based estimates and vary with home sealing, weather, and nearby sources.",
        who_benefits_most: who,
        effort_and_cost: effort,
        source_citation: src
      }
    };
  }

  function buildPlan(profile, aq) {
    const hi = profile.language === "hi";
    const t = (en, h) => (hi ? h : en);
    const isBiomass = profile.cooking_fuel === "firewood_coal_biomass" || profile.cooking_fuel === "kerosene_or_mixed";
    const who = t("children, older adults, and sensitive members", "बच्चे, बुजुर्ग और संवेदनशील सदस्य");

    const winSeal = item(
      "free-window-timing",
      t("Close street-facing windows during morning & night peaks", "सुबह और रात के पीक समय में खिड़कियाँ बंद रखें"),
      t("Keep outer windows shut 06:00–10:30 and after 17:30. Tuck a damp rolled cloth along loose gaps.", "सुबह 06:00–10:30 और शाम 17:30 के बाद बाहरी खिड़कियाँ बंद रखें और दरारों में गीला कपड़ा लगाएँ।"),
      "free",
      "indoor",
      t("Blocking stagnant cold air slows fine PM2.5 particles from drifting inside.", "ठंडी रुकी हवा रोकने से PM2.5 कण कमरों में कम प्रवेश करते हैं।"),
      t("Keeping windows sealed during peaks can keep indoor PM2.5 roughly 25–45% lower than outdoors.", "पीक समय में खिड़कियाँ बंद रखने से घर में PM2.5 लगभग 25–45% कम रह सकता है।"),
      "Medium",
      who,
      t("5 min · Free (₹0 / $0)", "5 मिनट · मुफ्त (₹0)"),
      "EPA Indoor Air Quality Guide",
      "06:00–10:30 & 17:30+"
    );

    const wetMop = item(
      "free-wet-mop",
      t("Wet mop floors instead of dry sweeping", "सूखी झाड़ू की जगह गीला पोंछा लगाएँ"),
      t("Use a damp mop or wet cloth once daily so settled soot leaves the room instead of kicking back into the air.", "रोज़ एक बार गीला पोंछा लगाएँ ताकि बैठी धूल हवा में न उड़े।"),
      "free",
      "indoor",
      t("Water traps settled dust so it does not resuspend at child breathing height.", "पानी धूल को बांध लेता है जिससे वह सांस के स्तर पर नहीं उड़ती।"),
      t("Wet mopping cuts short-term indoor dust spikes by roughly 20–40%.", "गीले पोंछे से सफाई के दौरान उड़ने वाले कण लगभग 20–40% कम होते हैं।"),
      "Medium",
      who,
      t("15 min/day · Free (₹0 / $0)", "15 मिनट · मुफ्त (₹0)"),
      "WHO Household Hygiene Guidance",
      "12:00–15:00"
    );

    const noSmoke = item(
      "free-no-indoor-smoke",
      t("Pause indoor incense, mosquito coils & tobacco smoke", "घर के अंदर अगरबत्ती, कॉइल और धूम्रपान से बचें"),
      t("Skip agarbatti, mosquito coils, and candles in closed rooms today.", "बंद कमरे में अगरबत्ती, मच्छर कॉइल या मोमबत्ती न जलाएँ।"),
      "free",
      "indoor",
      t("Smoldering coils and incense release concentrated ultrafine particles directly indoors.", "एक कॉइल या अगरबत्ती बंद कमरे में धुएँ के कण तेजी से बढ़ा देती है।"),
      t("Avoids sudden indoor PM2.5 jumps of 50–150+ µg/m³.", "घर के अंदर 50–150+ µg/m³ की अचानक PM2.5 बढ़ोतरी रोकता है।"),
      "High",
      who,
      t("0 min · Free (saves money)", "0 मिनट · मुफ्त"),
      "WHO 2021 AQG"
    );

    const cookItem = item(
      "free-kitchen-ventilation",
      t(isBiomass ? "Cook in the most airy spot & keep kids away from stove smoke" : "Vent cooking fumes at the source", isBiomass ? "हवादार जगह पर पकाएँ व बच्चों को धुएँ से दूर रखें" : "खाना बनाते समय धुआँ बाहर निकालें"),
      t(isBiomass ? "Cook in an open doorway/courtyard with dry split wood (never plastic/trash) and cover pots with lids." : "Run kitchen exhaust or crack only the kitchen window while frying, with bedroom doors shut.", isBiomass ? "खुले दरवाज़े/आँगन में सूखी लकड़ी से पकाएँ (प्लास्टिक/कचरा नहीं) और बर्तन ढकें।" : "तड़का लगाते समय एग्जॉस्ट चलाएँ या सिर्फ किचन की खिड़की खोलें।"),
      "free",
      "cooking",
      t("Venting cooking smoke at the source prevents PM2.5 from spreading into sleeping rooms.", "रसोई में ही धुआँ निकालने से PM2.5 सोने के कमरों में नहीं फैलता।"),
      t("Source venting or outdoor dry-wood cooking cuts bedroom PM2.5 exposure by roughly 40–70%.", "सही वेंटिलेशन से कमरे में धुएँ का असर लगभग 40–70% तक घट सकता है।"),
      "High",
      who,
      t("During meals · Free (₹0 / $0)", "खाना बनाते समय · मुफ्त"),
      "WHO Household Fuel Combustion Guidelines"
    );

    const maskItem = item(
      "mask-n95-fit",
      t("Wear a snug N95 / FFP2 mask (pinch the nose seal)", "सही फिट N95 / FFP2 मास्क पहनें"),
      t("Pinch the metal nose bridge with both hands so zero air leaks around the sides. Cloth/surgical masks don't block PM2.5.", "नाक की पट्टी को दोनों हाथों से दबाएँ ताकि किनारों से हवा न घुसे।"),
      "low",
      "mask",
      t("Electrostatic N95 fibers filter PM2.5 only when air passes through the mask rather than around gaps.", "N95 के फाइबर तभी कण छानते हैं जब किनारों से हवा लीक न हो।"),
      t("Well-fitted N95/FFP2 filters 90–95%+ of fine PM2.5 particles.", "सही फिट N95 मास्क 90–95%+ PM2.5 छानता है।"),
      "High",
      t("Commuters & older kids/adults (not for under age 2)", "यात्री व बड़े बच्चे/वयस्क (2 वर्ष से छोटे बच्चों के लिए नहीं)"),
      t("30 sec · ~₹50–₹120 ($0.75–$1.50)", "30 सेकंड · ~₹50–₹120"),
      "NIOSH / BIS IS 9473 Standards"
    );

    const healthItem = item(
      "priority-sensitive-health",
      t("Shelter sensitive members during peaks & keep rescue meds handy", "पीक समय में संवेदनशील सदस्यों को अंदर रखें"),
      t(`With AQI at ${aq.aqi}, keep ${who} inside during morning/evening smog and keep inhalers/meds nearby.`, `AQI ${aq.aqi} होने पर ${who} को सुबह-शाम अंदर रखें और इनहेलर/दवा पास रखें।`),
      "free",
      "routine",
      t("Avoiding peak smog lowers airway inflammation and flare-up risk.", "पीक समय में बाहर न निकलने से फेफड़ों में सूजन का खतरा कम होता है।"),
      t("Staying indoors during peaks cuts daily personal PM2.5 dose by roughly 30–55%.", "पीक घंटों में अंदर रहने से दैनिक PM2.5 संपर्क लगभग 30–55% घट सकता है।"),
      "High",
      who,
      t("Routine shift · Free", "दिनचर्या बदलाव · मुफ्त"),
      "WHO 2021 AQG; GINA Asthma Guidance"
    );

    const diyFilter = item(
      "lowcost-diy-fan-filter",
      t("DIY Box-Fan Filter for 1 bedroom", "एक कमरे के लिए कम खर्चे वाला DIY बॉक्स-फैन फिल्टर"),
      t("Tape a pleated MERV-13 filter snugly to the back of a table/box fan in the main sleeping room.", "सोने के कमरे में पंखे के पीछे MERV-13 फिल्टर टेप से लगाएँ।"),
      "low",
      "indoor",
      t("Pulls indoor air through pleated media to trap PM2.5 continuously.", "पंखा कमरे की हवा को फिल्टर से गुजारकर PM2.5 छानता है।"),
      t("Cuts single-room PM2.5 by roughly 40–65%.", "एक बंद कमरे का PM2.5 लगभग 40–65% तक कम कर सकता है।"),
      "High",
      who,
      t("20 min · ~₹1,500–₹2,800 ($20–$35)", "20 मिनट · ~₹1,500–₹2,800"),
      "ASHRAE / Harvard Healthy Buildings"
    );

    const plantsHonest = item(
      "lowcost-plants-honest-aid",
      t("Indoor plants: a minor comfort aid — NOT a smog fix", "घर के पौधे: हल्का सुकून देते हैं — स्मॉग का इलाज नहीं"),
      t("Keep plants for greenery, but rely on window sealing, wet mopping, or filtration for PM2.5.", "पौधे हरियाली के लिए रखें, पर PM2.5 बचाव के लिए सीलिंग, गीले पोंछे या फिल्टर पर भरोसा करें।"),
      "low",
      "indoor",
      t("Normal houseplants lack airflow to scrub fine smoke from lived-in rooms.", "सामान्य पौधे कमरे की हवा से तेजी से PM2.5 साफ नहीं कर सकते।"),
      t("Chamber reviews show houseplants remove <1–5% of airborne PM2.5 indoors.", "वैज्ञानिक समीक्षा में पौधे कमरे में केवल <1–5% PM2.5 घटाते हैं।"),
      "High",
      who,
      t("Optional · ~₹100–₹300", "वैकल्पिक · ~₹100–₹300"),
      "Cummings & Waring (2020), JESEE"
    );

    const hepaItem = item(
      "purchase-hepa-cadr",
      t("Optional purchase: True HEPA purifier sized by room CADR", "वैकल्पिक खरीद: कमरे के आकार अनुसार True HEPA प्यूरीफायर"),
      t("If budget allows, choose True HEPA H13 (no ionizer/ozone) with ~250–350 m³/h CADR for a 200 sq ft bedroom.", "बजट हो तो 200 वर्ग फुट कमरे के लिए ~250–350 m³/h CADR वाला True HEPA H13 चुनें।"),
      "moderate",
      "indoor",
      t("True HEPA captures ≥99.95% of particles per pass at 4–5 air changes/hr.", "True HEPA बंद कमरे की हवा को हर घंटे 4–5 बार साफ करता है।"),
      t("Properly sized HEPA in a closed room lowers PM2.5 by roughly 55–80%.", "बंद कमरे में सही HEPA प्यूरीफायर PM2.5 को लगभग 55–80% घटा सकता है।"),
      "High",
      who,
      t("Optional · ~₹6,500–₹14,000 ($80–$180)", "वैकल्पिक · ~₹6,500–₹14,000"),
      "EPA Air Cleaners Guide; AHAM CADR"
    );

    const swapItem = item(
      "swap-clean",
      t(isBiomass ? "Dry wood sorting & clean-cooking transition" : "Compost winter leaves instead of neighborhood burning", isBiomass ? "सूखी लकड़ी का उपयोग व स्वच्छ ईंधन की ओर कदम" : "सूखी पत्तियाँ जलाने के बजाय खाद बनाएँ"),
      t(isBiomass ? "Never burn plastic or damp leaves; dry wood in sun and explore LPG subsidies." : "Ask your RWA/guard to compost or bag dry winter leaves rather than burning them.", isBiomass ? "प्लास्टिक या गीली पत्ती न जलाएँ; सूखी लकड़ी उपयोग करें और LPG सब्सिडी की जानकारी लें।" : "RWA/गार्ड से पत्तियाँ जलाने के बजाय खाद या गाड़ी में डालने का अनुरोध करें।"),
      "free",
      "swap",
      t("Stops dense ground-level smoke plumes during morning inversion.", "सुबह की ठंडी हवा में फंसने वाला घना धुआँ तुरंत रुकता है।"),
      t("Prevents localized PM2.5 spikes of 100–300+ µg/m³.", "आसपास 100–300+ µg/m³ के जहरीले धुएँ के झोंकों को रोकता है।"),
      "High",
      who,
      t("5 min · Free (₹0 / $0)", "5 मिनट · मुफ्त (₹0)"),
      "WHO / CPCB Clean Air Action"
    );

    return {
      plan_id: "static-" + Date.now().toString(36),
      generated_at: new Date().toISOString(),
      language: profile.language,
      generation_mode: "grounded_fallback",
      model_used: "browser-evidence-engine-v1",
      air_snapshot: {
        aqi: aq.aqi,
        aqi_band: aq.aqi_band,
        aqi_band_local: aq.aqi_band_local,
        main_pollutant: aq.main_pollutant,
        pm25_ugm3: aq.pm25_ugm3,
        pm10_ugm3: aq.pm10_ugm3,
        weather_summary: `${aq.temperature_c}°C, ${aq.humidity_pct}% RH, wind ${aq.wind_kmh} km/h ${aq.wind_direction}`,
        plain_language_meaning: aq.band_meaning,
        inversion_note: t(`Winter inversion risk: ${aq.inversion_risk}.`, `सर्दियों में धुंध फँसने का जोखिम: ${aq.inversion_risk}।`)
      },
      top_3_priorities: [healthItem, isBiomass ? cookItem : winSeal, maskItem],
      timeline: {
        best_outdoor_window: t("Brief errands are safest around 13:30–16:00 when afternoon sun disperses surface smog.", "दोपहर 13:30–16:00 के बीच बाहर के छोटे काम सबसे सुरक्षित हैं।"),
        morning: [winSeal],
        daytime: [wetMop, cookItem],
        evening: [noSmoke]
      },
      commute_and_mask_guidance: [maskItem],
      indoor_air_checklist: {
        free: [winSeal, wetMop, noSmoke, cookItem],
        low_cost: [diyFilter, plantsHonest],
        purchase: [hepaItem]
      },
      sustainable_swap_of_the_week: swapItem,
      your_impact_today: {
        summary: t(`Stacking free timing, sealing, wet mopping, and N95 fit cuts exposure for your ${profile.household_size}-person home.`, `आज के मुफ्त उपाय आपके ${profile.household_size} सदस्यों वाले परिवार का प्रदूषण संपर्क काफी घटा सकते हैं।`),
        estimated_exposure_reduction_range: t("Roughly 30–55% lower PM2.5 exposure (estimate)", "लगभग 30–55% कम PM2.5 संपर्क (अनुमान)"),
        free_actions_count: 5,
        who_context_note: t(`PM2.5 (${aq.pm25_ugm3} µg/m³) is ~${aq.who_pm25_ratio}× the WHO 24h guideline (15 µg/m³).`, `PM2.5 (${aq.pm25_ugm3} µg/m³) WHO मानक से ~${aq.who_pm25_ratio}× है।`),
        encouragement_note: t("Start with your Top 3 free steps first.", "पहले शीर्ष 3 मुफ्त कदमों से शुरुआत करें।")
      },
      medical_safety_note: t("Not medical advice. Seek emergency care immediately for chest pain, severe breathlessness, bluish lips, or an inhaler not helping.", "यह चिकित्सा सलाह नहीं है। सीने में दर्द, गंभीर सांस फूलने या इनहेलर काम न करने पर तुरंत अस्पताल जाएं।"),
      sources_cited: ["WHO 2021 AQG", "US EPA & India CPCB AQI", "ASHRAE / Harvard Healthy Buildings", "NIOSH / BIS N95"]
    };
  }

  function simulateWhatIf({ profile, air_quality: aq, scenario: s }) {
    const hi = profile.language === "hi";
    const baseline = Math.round(Math.max(5, aq.pm25_ugm3 * 0.72) * 10) / 10;
    const cf = { unmasked_main_road: [1, 1], enclosed_transit_or_carpool: [0.76, 0.88], side_lanes_and_n95: [0.68, 0.82], stay_indoors_wfh: [0.58, 0.75] }[s.commute_choice] || [1, 1];
    const vf = { open_all_day: [1, 1], peak_sealed_afternoon_airing: [0.6, 0.78] }[s.ventilation_choice] || [1, 1];
    const inf = { none: [1, 1], wet_mop_and_no_smoke: [0.76, 0.88], diy_box_fan: [0.42, 0.62], hepa_purifier: [0.28, 0.48] }[s.indoor_cleaner_choice] || [1, 1];
    let low = baseline * cf[0] * vf[0] * inf[0];
    let high = baseline * cf[1] * vf[1] * inf[1];
    if (s.cooking_choice === "indoor_biomass_unvented") { low += 45; high += 90; }
    else if (s.cooking_choice === "vented_or_outdoor_biomass") { low += 10; high += 22; }
    low = Math.round(Math.max(3, low) * 10) / 10;
    high = Math.round(Math.max(low + 2, high) * 10) / 10;
    const redLow = Math.max(0, Math.round((1 - high / baseline) * 100));
    const redHigh = Math.max(redLow, Math.min(90, Math.round((1 - low / baseline) * 100)));
    const vol = Math.round(s.room_area_sqft * 0.092903 * (s.ceiling_height_m || 2.7) * 10) / 10;
    const cadrM3 = Math.round(vol * 4.5);
    const cadrCfm = Math.round(cadrM3 / 1.699);

    return {
      baseline_pm25_ugm3: baseline,
      simulated_pm25_low: low,
      simulated_pm25_high: high,
      simulated_aqi_low: pm25ToAqi(low),
      simulated_aqi_high: pm25ToAqi(high),
      reduction_pct_low: redLow,
      reduction_pct_high: redHigh,
      safe_ventilation_window: hi ? "दोपहर 13:30–15:30 के बीच 15–20 मिनट क्रॉस-वेंटिलेशन सबसे सुरक्षित है।" : "Best airing window: 15–20 min around 13:30–15:30; keep outer windows sealed 06:00–10:30 and 17:30+.",
      cadr_sizing: {
        room_area_sqft: s.room_area_sqft,
        room_volume_m3: vol,
        recommended_cadr_m3h: cadrM3,
        recommended_cadr_cfm: cadrCfm,
        ach_target: "4–5 ACH",
        note: hi ? `${s.room_area_sqft} वर्ग फुट के कमरे के लिए ~${cadrM3} m³/h (${cadrCfm} CFM) CADR चुनें।` : `For a closed ${s.room_area_sqft} sq ft room (4–5 ACH), look for ≥${cadrM3} m³/h (~${cadrCfm} CFM) CADR.`
      },
      summary: hi ? `इस संयोजन से दैनिक PM2.5 संपर्क ~${baseline} से घटकर ~${low}–${high} µg/m³ रह सकता है।` : `This combination could bring daily PM2.5 exposure from ~${baseline} µg/m³ down to ~${low}–${high} µg/m³.`,
      why_it_matters: {
        what_it_does: hi ? "सफर, खिड़की, सफाई और रसोई के उपायों को साथ अपनाने से कुल कण संपर्क घटता है।" : "Stacking commute, sealing, indoor cleaning, and clean cooking reduces total inhaled PM2.5.",
        estimated_effect: hi ? `अनुमानित कमी: लगभग ${redLow}–${redHigh}%` : `Estimated exposure reduction: roughly ${redLow}–${redHigh}%`,
        confidence: "Medium",
        estimate_note: "Conservative research-based estimate; varies with home sealing and local sources.",
        who_benefits_most: hi ? "बच्चे, बुजुर्ग और अस्थमा/COPD सदस्य" : "Children, older adults, and sensitive members",
        effort_and_cost: hi ? "विकल्प अनुसार मुफ्त से मध्यम" : "Free to moderate depending on filter choice",
        source_citation: "WHO 2021 AQG; EPA & ASHRAE Filtration Models"
      }
    };
  }

  function buildCommunityKit(aq, lang) {
    const hi = lang === "hi";
    return {
      city: aq.city,
      aqi: aq.aqi,
      aqi_band: aq.aqi_band,
      language: lang,
      neighborhood_checklist: [
        item("comm-no-leaf-burning", hi ? "पत्तियाँ व कचरा जलाना रोकें" : "Stop open leaf & waste burning", hi ? "RWA गार्ड से पत्तियाँ न जलाने का अनुरोध करें।" : "Ask RWA guards to compost/bag dry leaves instead of burning.", "free", "community", hi ? "खुले में आग न जलाने से घना धुआँ रुकता है।" : "Eliminates dense ground-level smoke plumes.", hi ? "100–300+ µg/m³ के स्थानीय झोंके रुकते हैं।" : "Prevents 100–300+ µg/m³ neighborhood spikes.", "High", hi ? "बच्चे, बुजुर्ग, गार्ड" : "Children, seniors, guards", hi ? "15 मिनट · मुफ्त" : "15 min · Free", "CPCB Winter Plan"),
        item("comm-no-idling", hi ? "स्कूल गेट पर इंजन बंद (No-Idling)" : "School-gate No-Idling zone", hi ? "स्कूल गेट पर 30 सेकंड से ज्यादा रुकने पर इंजन बंद कराएँ।" : "Remind vans/cars to switch off engines while waiting at pickup.", "free", "community", hi ? "बच्चों की ऊँचाई पर धुआँ तुरंत कम होता है।" : "Cuts tailpipe exhaust at child breathing height.", hi ? "गेट पर प्रदूषण ~20–40% घटता है।" : "Cuts gate-side soot by roughly 20–40%.", "High", hi ? "स्कूली बच्चे" : "Schoolchildren", hi ? "10 मिनट · मुफ्त" : "10 min · Free", "EPA Idle-Free Schools")
      ].map((x) => ({ id: x.id, title: x.title, description: x.action, audience: hi ? "RWA / स्कूल" : "RWA / School", effort_and_cost: x.why_it_matters.effort_and_cost, why_it_matters: x.why_it_matters })),
      school_advisory_template: `SCHOOL AIR QUALITY ADVISORY (${aq.city}) — AQI: ${aq.aqi} (${aq.aqi_band}), PM2.5: ${aq.pm25_ugm3} µg/m³.\n1. Move morning assembly & outdoor sports indoors.\n2. Keep asthma rescue inhalers accessible.\n3. Enforce No-Idling at school gates.`,
      workplace_advisory_template: `WORKPLACE CLEAN AIR NOTICE (${aq.city}) — AQI: ${aq.aqi} (${aq.aqi_band}).\n1. Provide N95 masks to outdoor staff.\n2. Offer flexible/remote options for sensitive staff.\n3. Zero open burning & wet-mop corridors.`,
      whatsapp_share_summary: `CleanAir Alert (${aq.city}): AQI ${aq.aqi} (${aq.aqi_band}), PM2.5 ${aq.pm25_ugm3} µg/m³. 3 Free Steps: 1) Shut windows 6-10:30 AM & after 5:30 PM; 2) Wet mop instead of sweeping; 3) Wear a snug N95 outside.`
    };
  }

  function buildChatReply({ question, profile, air_quality: aq }) {
    const hi = profile.language === "hi";
    const redFlag = /(chest pain|can'?t breathe|cannot breathe|severe breathlessness|blue lips|inhaler.*not working|सीने में दर्द|सांस नहीं आ रही)/i.test(question);
    if (redFlag) {
      return {
        answer: hi ? "तत्काल चिकित्सा सहायता लें: सीने में दर्द या गंभीर सांस फूलने पर तुरंत 112/108 पर कॉल करें या नज़दीकी अस्पताल जाएं।" : "Please seek urgent medical care right away (call 112/108/911 or go to emergency care). I cannot provide a medical diagnosis.",
        action_tips: [hi ? "तुरंत आपातकालीन सहायता लें।" : "Call emergency services immediately."],
        medical_red_flag_triggered: true,
        sources_cited: ["WHO / GINA Red-Flag Guidance"]
      };
    }
    return {
      answer: hi
        ? `${aq.city} में अभी AQI ${aq.aqi} (${aq.aqi_band_local}) और PM2.5 ${aq.pm25_ugm3} µg/m³ है। सुबह-शाम बाहर भारी गतिविधि व साइकिलिंग टालें, खिड़कियाँ बंद रखें, गीला पोंछा लगाएँ और बाहर N95 मास्क पहनें।`
        : `In ${aq.city}, AQI is currently ${aq.aqi} (${aq.aqi_band}, PM2.5 ${aq.pm25_ugm3} µg/m³ — ${aq.who_pm25_ratio}× WHO 24h guideline). Avoid vigorous outdoor play/cycling during peaks, keep windows sealed 06:00–10:30 & 17:30+, wet-mop indoors, and wear a snug N95/FFP2 outside.`,
      action_tips: [
        hi ? "दोपहर 13:30–15:30 के बीच केवल 15 मिनट वेंटिलेशन करें।" : "Limit airing to ~15 min around 13:30–15:30.",
        hi ? "किसी भी गंभीर लक्षण पर तुरंत डॉक्टर से मिलें।" : "Seek medical care promptly for chest pain or severe breathlessness."
      ],
      medical_red_flag_triggered: false,
      sources_cited: ["WHO 2021 AQG", "US EPA & India CPCB"]
    };
  }

  window.CLEANAIR_ENGINE = {
    fetchLiveAirQuality,
    buildPlan,
    simulateWhatIf,
    buildCommunityKit,
    buildChatReply
  };
})();
