/* Interactive What-If Exposure Simulator & HEPA CADR Sizing Calculator */
(function () {
  const { useState, useEffect } = React;
  const html = htm.bind(React.createElement);

  function WhatIfSimulatorView({ profile, aq, t }) {
    const { WhyMattersBox } = window.CLEANAIR_COMPONENTS;
    const hi = profile.language === "hi";
    const [scenario, setScenario] = useState({
      commute_choice: profile.commute_mode === "work_from_home" ? "stay_indoors_wfh" : "side_lanes_and_n95",
      ventilation_choice: "peak_sealed_afternoon_airing",
      indoor_cleaner_choice: profile.budget_level === "moderate" ? "hepa_purifier" : (profile.budget_level === "low" ? "diy_box_fan" : "wet_mop_and_no_smoke"),
      cooking_choice: profile.cooking_fuel === "firewood_coal_biomass" ? "vented_or_outdoor_biomass" : "lpg_or_induction",
      room_area_sqft: 180,
      ceiling_height_m: 2.7
    });
    const [simResult, setSimResult] = useState(null);
    const [simLoading, setSimLoading] = useState(false);

    useEffect(() => {
      if (!aq) return;
      let cancelled = false;
      setSimLoading(true);
      if (window.__CLEANAIR_STATIC_ONLY__ && window.CLEANAIR_ENGINE) {
        setSimResult(window.CLEANAIR_ENGINE.simulateWhatIf({ profile, air_quality: aq, scenario }));
        setSimLoading(false);
        return undefined;
      }
      fetch("/api/simulate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ profile, air_quality: aq, scenario })
      })
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null)
        .then((data) => {
          const resolved = data || (window.CLEANAIR_ENGINE
            ? window.CLEANAIR_ENGINE.simulateWhatIf({ profile, air_quality: aq, scenario })
            : null);
          if (!cancelled && resolved) setSimResult(resolved);
        })
        .finally(() => {
          if (!cancelled) setSimLoading(false);
        });
      return () => {
        cancelled = true;
      };
    }, [aq, profile, scenario]);

    if (!aq) return null;

    return html`
      <div class="space-y-5">
        <section class="card-surface p-4 sm:p-5 space-y-4" aria-labelledby="sim-heading">
          <div>
            <h2 id="sim-heading" class="text-lg font-extrabold text-slate-900">
              🎛 ${hi ? "What-If सिमुलेटर और इंडोर एयर कोच (IAQ)" : "What-If Exposure Simulator & IAQ Coach"}
            </h2>
            <p class="text-xs text-slate-600 mt-0.5">
              ${hi
                ? "अलग-अलग बदलाव आज़माकर देखें कि सफर, खिड़की बंद करने और घर के उपायों से PM2.5 संपर्क कितना कम हो सकता है।"
                : "Compare everyday choices to see how commute swaps, safe ventilation windows, and indoor filtration change your estimated PM2.5 exposure."}
            </p>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            <div>
              <label htmlFor="sim-commute" class="block font-semibold text-slate-700 mb-1">${hi ? "सफर का विकल्प" : "Commute Choice"}</label>
              <select
                id="sim-commute"
                value=${scenario.commute_choice}
                onChange=${(e) => setScenario({ ...scenario, commute_choice: e.target.value })}
                class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white"
              >
                <option value="unmasked_main_road">${hi ? "बिना मास्क मुख्य सड़क (Baseline)" : "Unmasked on main road (Baseline)"}</option>
                <option value="enclosed_transit_or_carpool">${hi ? "मेट्रो / बंद बस / AC कारपूल" : "Enclosed metro / AC carpool"}</option>
                <option value="side_lanes_and_n95">${hi ? "अंदरूनी गली + फिट N95/FFP2 मास्क" : "Side lanes + fitted N95/FFP2 mask"}</option>
                <option value="stay_indoors_wfh">${hi ? "घर से काम / दोपहर को छोटा काम" : "Work from home / midday errand only"}</option>
              </select>
            </div>

            <div>
              <label htmlFor="sim-ventilation" class="block font-semibold text-slate-700 mb-1">${hi ? "खिड़कियाँ और वेंटिलेशन" : "Ventilation Timing"}</label>
              <select
                id="sim-ventilation"
                value=${scenario.ventilation_choice}
                onChange=${(e) => setScenario({ ...scenario, ventilation_choice: e.target.value })}
                class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white"
              >
                <option value="open_all_day">${hi ? "पूरे दिन खिड़कियाँ खुली" : "Windows open all day"}</option>
                <option value="peak_sealed_afternoon_airing">${hi ? "सुबह-शाम बंद + दोपहर 15 मिनट हवा" : "Peak-sealed + brief afternoon airing"}</option>
              </select>
            </div>

            <div>
              <label htmlFor="sim-indoor" class="block font-semibold text-slate-700 mb-1">${hi ? "घर के अंदर हवा सुधार" : "Indoor Air Mitigation"}</label>
              <select
                id="sim-indoor"
                value=${scenario.indoor_cleaner_choice}
                onChange=${(e) => setScenario({ ...scenario, indoor_cleaner_choice: e.target.value })}
                class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white"
              >
                <option value="none">${hi ? "कोई विशेष उपाय नहीं" : "None"}</option>
                <option value="wet_mop_and_no_smoke">${hi ? "गीला पोंछा + अगरबत्ती/धुआँ बंद (मुफ्त)" : "Wet mop + zero indoor smoke (Free)"}</option>
                <option value="diy_box_fan">${hi ? "DIY बॉक्स-फैन MERV-13 फ़िल्टर (कम खर्च)" : "DIY box-fan MERV-13 filter (Low cost)"}</option>
                <option value="hepa_purifier">${hi ? "सही CADR वाला True HEPA प्यूरीफायर" : "Right-sized True HEPA purifier"}</option>
              </select>
            </div>

            <div>
              <label htmlFor="sim-cooking" class="block font-semibold text-slate-700 mb-1">${hi ? "रसोई ईंधन व धुआँ नियंत्रण" : "Cooking Setup"}</label>
              <select
                id="sim-cooking"
                value=${scenario.cooking_choice}
                onChange=${(e) => setScenario({ ...scenario, cooking_choice: e.target.value })}
                class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white"
              >
                <option value="lpg_or_induction">${hi ? "LPG / इंडक्शन + एग्जॉस्ट" : "LPG / Induction + exhaust"}</option>
                <option value="vented_or_outdoor_biomass">${hi ? "बाहर/दरवाज़े पर सूखी लकड़ी से पकाना" : "Open doorway / dry wood + lid"}</option>
                <option value="indoor_biomass_unvented">${hi ? "बंद कमरे में लकड़ी/कोयला (बिना एग्जॉस्ट)" : "Indoor firewood/coal without exhaust"}</option>
              </select>
            </div>
          </div>

          ${simResult && html`
            <div aria-live="polite" class="rounded-2xl bg-gradient-to-br from-teal-50 to-sky-50 border border-teal-200 p-4 space-y-3">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="text-xs font-bold uppercase tracking-wide text-teal-900">
                  ${simLoading ? "..." : (hi ? "सिमुलेशन परिणाम (अनुमान)" : "Simulated Daily Exposure (Estimate)")}
                </span>
                <span class="text-xs font-extrabold px-3 py-1 rounded-full bg-teal-700 text-white">
                  ${simResult.reduction_pct_low}–${simResult.reduction_pct_high}% ${hi ? "अनुमानित कमी" : "est. reduction"}
                </span>
              </div>

              <div class="grid grid-cols-2 gap-3 text-center">
                <div class="bg-white rounded-xl p-3 border border-slate-200">
                  <div class="text-xs text-slate-500">${hi ? "बिना बचाव बेसलाइन" : "Unmitigated Baseline"}</div>
                  <div class="text-xl font-extrabold text-slate-800">${simResult.baseline_pm25_ugm3} µg/m³</div>
                </div>
                <div class="bg-white rounded-xl p-3 border border-teal-300">
                  <div class="text-xs text-teal-800 font-semibold">${hi ? "आपके विकल्पों के साथ" : "With Your Choices"}</div>
                  <div class="text-xl font-extrabold text-teal-800">
                    ${simResult.simulated_pm25_low}–${simResult.simulated_pm25_high} µg/m³
                  </div>
                  <div class="text-[11px] text-slate-500">AQI ~${simResult.simulated_aqi_low}–${simResult.simulated_aqi_high}</div>
                </div>
              </div>

              <p class="text-sm text-slate-800 font-medium">${simResult.summary}</p>
              <div class="p-3 rounded-xl bg-white border border-teal-200 text-xs text-slate-700">
                <strong>🪟 ${hi ? "सुरक्षित वेंटिलेशन समय:" : "Safe Ventilation Window:"}</strong> ${simResult.safe_ventilation_window}
              </div>
              <${WhyMattersBox} why=${simResult.why_it_matters} t=${t} defaultOpen=${true} />
            </div>
          `}
        </section>

        <section class="card-surface p-4 sm:p-5 space-y-3" aria-labelledby="cadr-heading">
          <h3 id="cadr-heading" class="text-base font-extrabold text-slate-900">
            📐 ${hi ? "HEPA प्यूरीफायर CADR आकार कैलकुलेटर (IAQ कोच)" : "Room Purifier CADR Sizing Calculator (IAQ Coach)"}
          </h3>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center text-sm">
            <div>
              <label htmlFor="cadr-area-slider" class="block font-semibold text-slate-700 mb-1">
                ${hi ? `कमरे का क्षेत्रफल: ${scenario.room_area_sqft} वर्ग फुट` : `Bedroom Area: ${scenario.room_area_sqft} sq ft`}
              </label>
              <input
                id="cadr-area-slider"
                type="range"
                min="60"
                max="600"
                step="20"
                aria-valuetext=${`${scenario.room_area_sqft} square feet`}
                value=${scenario.room_area_sqft}
                onChange=${(e) => setScenario({ ...scenario, room_area_sqft: Number(e.target.value) })}
                class="w-full accent-teal-700 touch-target"
              />
            </div>
            ${simResult && simResult.cadr_sizing && html`
              <div class="bg-slate-50 border border-slate-200 rounded-xl p-3 text-xs space-y-1">
                <div class="font-bold text-slate-900">
                  ${hi ? "अनुशंसित न्यूनतम CADR:" : "Recommended Minimum CADR:"} ${simResult.cadr_sizing.recommended_cadr_m3h} m³/h (${simResult.cadr_sizing.recommended_cadr_cfm} CFM)
                </div>
                <div class="text-slate-600">${simResult.cadr_sizing.note}</div>
              </div>
            `}
          </div>
        </section>
      </div>
    `;
  }

  window.CLEANAIR_COMPONENTS = window.CLEANAIR_COMPONENTS || {};
  window.CLEANAIR_COMPONENTS.WhatIfSimulatorView = WhatIfSimulatorView;
})();
