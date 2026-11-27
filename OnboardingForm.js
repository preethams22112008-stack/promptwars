/* Accessible <2-minute household onboarding wizard */
(function () {
  const html = htm.bind(React.createElement);

  function OnboardingForm({ profile, setProfile, onSubmit, loading, onDetectGps, gpsStatus, t }) {
    const hi = profile.language === "hi";
    const toggleArray = (field, value, exclusiveNone = false) => {
      const current = profile[field] || [];
      let next;
      if (exclusiveNone && value === "none") {
        next = ["none"];
      } else {
        const filtered = exclusiveNone ? current.filter((x) => x !== "none") : [...current];
        next = filtered.includes(value)
          ? filtered.filter((x) => x !== value)
          : [...filtered, value];
        if (next.length === 0) next = exclusiveNone ? ["none"] : [value];
      }
      setProfile({ ...profile, [field]: next });
    };

    const ageOptions = [
      ["infant_toddler", hi ? "शिशु (0-4)" : "Infant/Toddler (0-4)"],
      ["school_child", hi ? "स्कूली बच्चे (5-17)" : "School Child (5-17)"],
      ["adult", hi ? "वयस्क (18-59)" : "Adult (18-59)"],
      ["senior", hi ? "बुजुर्ग (60+)" : "Senior (60+)"]
    ];

    const healthOptions = [
      ["none", hi ? "कोई नहीं" : "None"],
      ["asthma", hi ? "अस्थमा" : "Asthma"],
      ["copd", hi ? "COPD / सांस रोग" : "COPD"],
      ["heart_condition", hi ? "दिल की बीमारी" : "Heart Condition"],
      ["pregnancy", hi ? "गर्भावस्था" : "Pregnancy"],
      ["allergies", hi ? "एलर्जी / साइनस" : "Allergies"]
    ];

    return html`
      <form
        onSubmit=${(e) => {
          e.preventDefault();
          onSubmit(profile);
        }}
        class="space-y-4"
      >
        <section class="card-surface p-4 sm:p-5 space-y-4" aria-labelledby="setup-loc-heading">
          <div>
            <h2 id="setup-loc-heading" class="text-lg font-bold text-slate-900">
              ${hi ? "1. आपका स्थान और परिवार (2 मिनट से कम)" : "1. Location & Household (< 2 min)"}
            </h2>
            <p class="text-xs text-slate-600">
              ${hi ? "केवल जरूरी जानकारी दें ताकि योजना आपके घर और बजट के अनुसार बन सके।" : "Minimal details to tailor air timing, commute, and home hacks to your reality."}
            </p>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="input-city" class="block text-sm font-semibold text-slate-700 mb-1">
                ${hi ? "शहर *" : "City *"}
              </label>
              <div class="flex gap-2">
                <input
                  id="input-city"
                  type="text"
                  required
                  value=${profile.city}
                  onChange=${(e) => setProfile({ ...profile, city: e.target.value, latitude: null, longitude: null })}
                  placeholder="Delhi, Mumbai, London..."
                  class="touch-target flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                />
                <button
                  type="button"
                  onClick=${onDetectGps}
                  aria-label="Auto detect GPS coordinates"
                  class="touch-target px-3 py-2 rounded-xl border border-teal-700 text-teal-800 text-xs font-bold bg-teal-50 hover:bg-teal-100"
                >
                  📍 ${hi ? "GPS" : "Auto"}
                </button>
              </div>
              <div class="flex flex-wrap gap-1.5 mt-2" role="group" aria-label="Quick city selection">
                ${["Delhi", "Noida", "Mumbai", "Bengaluru", "Lucknow", "London"].map((c) => html`
                  <button
                    key=${c}
                    type="button"
                    onClick=${() => setProfile({ ...profile, city: c, latitude: null, longitude: null })}
                    class="text-xs px-2.5 py-1 rounded-full border border-slate-300 bg-slate-100 hover:bg-slate-200"
                  >
                    ${c}
                  </button>
                `)}
              </div>
              <p aria-live="polite" class="text-xs text-teal-800 mt-1 min-h-[1rem]">${gpsStatus}</p>
            </div>

            <div>
              <label htmlFor="input-neighborhood" class="block text-sm font-semibold text-slate-700 mb-1">
                ${hi ? "मोहल्ला / इलाका (वैकल्पिक)" : "Neighborhood (optional)"}
              </label>
              <input
                id="input-neighborhood"
                type="text"
                value=${profile.neighborhood || ""}
                onChange=${(e) => setProfile({ ...profile, neighborhood: e.target.value })}
                placeholder="e.g. Rohini, Indiranagar..."
                class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              />
              <label htmlFor="input-household-size" class="block text-sm font-semibold text-slate-700 mt-3 mb-1">
                ${hi ? "परिवार में सदस्य" : "Household Size"}
              </label>
              <input
                id="input-household-size"
                type="number"
                min="1"
                max="20"
                value=${profile.household_size}
                onChange=${(e) => setProfile({ ...profile, household_size: Math.max(1, Number(e.target.value) || 1) })}
                class="touch-target w-28 rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              />
            </div>
          </div>

          <fieldset>
            <legend class="block text-sm font-semibold text-slate-700 mb-1.5">
              ${hi ? "घर में आयु वर्ग" : "Household Age Groups"}
            </legend>
            <div class="flex flex-wrap gap-2">
              ${ageOptions.map(([val, lbl]) => {
                const active = profile.age_groups.includes(val);
                return html`
                  <button
                    key=${val}
                    type="button"
                    aria-pressed=${active}
                    onClick=${() => toggleArray("age_groups", val, false)}
                    class=${`touch-target px-3 py-2 rounded-xl text-xs font-semibold border transition ${
                      active ? "bg-teal-700 text-white border-teal-800" : "bg-white text-slate-700 border-slate-300"
                    }`}
                  >
                    ${active ? "✓ " : ""}${lbl}
                  </button>
                `;
              })}
            </div>
          </fieldset>

          <fieldset>
            <legend class="block text-sm font-semibold text-slate-700 mb-1.5">
              ${hi ? "स्वास्थ्य संवेदनशीलता" : "Health Sensitivities"}
            </legend>
            <div class="flex flex-wrap gap-2">
              ${healthOptions.map(([val, lbl]) => {
                const active = profile.health_conditions.includes(val);
                return html`
                  <button
                    key=${val}
                    type="button"
                    aria-pressed=${active}
                    onClick=${() => toggleArray("health_conditions", val, true)}
                    class=${`touch-target px-3 py-2 rounded-xl text-xs font-semibold border transition ${
                      active ? "bg-teal-700 text-white border-teal-800" : "bg-white text-slate-700 border-slate-300"
                    }`}
                  >
                    ${active ? "✓ " : ""}${lbl}
                  </button>
                `;
              })}
            </div>
          </fieldset>
        </section>

        <section class="card-surface p-4 sm:p-5 space-y-4" aria-labelledby="setup-home-heading">
          <h2 id="setup-home-heading" class="text-lg font-bold text-slate-900">
            ${hi ? "2. घर, सफर, रसोई और बजट" : "2. Home, Commute, Cooking & Budget"}
          </h2>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            <div>
              <label htmlFor="select-home-type" class="block font-semibold text-slate-700 mb-1">${hi ? "घर का प्रकार" : "Home Type"}</label>
              <select id="select-home-type" value=${profile.home_type} onChange=${(e) => setProfile({ ...profile, home_type: e.target.value })} class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white">
                <option value="apartment">${hi ? "अपार्टमेंट / फ्लैट" : "Apartment / Flat"}</option>
                <option value="independent_house">${hi ? "स्वतंत्र मकान" : "Independent House"}</option>
                <option value="shared_room_or_informal">${hi ? "साझा कमरा / छोटा घर" : "Shared Room / Informal Housing"}</option>
              </select>
            </div>

            <div>
              <label htmlFor="select-windows" class="block font-semibold text-slate-700 mb-1">${hi ? "खिड़कियों की सीलिंग" : "Windows & Gaps"}</label>
              <select id="select-windows" value=${profile.windows_sealing} onChange=${(e) => setProfile({ ...profile, windows_sealing: e.target.value })} class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white">
                <option value="well_sealed">${hi ? "अच्छी सील (कम दरारें)" : "Well sealed"}</option>
                <option value="some_gaps">${hi ? "कुछ दरारें" : "Some gaps"}</option>
                <option value="drafty_or_unsealed">${hi ? "खुली दरारें / हवा आती है" : "Drafty / many gaps"}</option>
              </select>
            </div>

            <div>
              <label htmlFor="select-kitchen" class="block font-semibold text-slate-700 mb-1">${hi ? "रसोई और वेंटिलेशन" : "Kitchen Type"}</label>
              <select id="select-kitchen" value=${profile.kitchen_type} onChange=${(e) => setProfile({ ...profile, kitchen_type: e.target.value })} class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white">
                <option value="enclosed_with_exhaust">${hi ? "बंद रसोई (एग्जॉस्ट/चिमनी है)" : "Enclosed with exhaust/chimney"}</option>
                <option value="enclosed_no_exhaust">${hi ? "बंद रसोई (एग्जॉस्ट नहीं)" : "Enclosed without exhaust"}</option>
                <option value="open_or_semi_outdoor">${hi ? "खुली / आँगन रसोई" : "Open or semi-outdoor kitchen"}</option>
              </select>
            </div>

            <div>
              <label htmlFor="select-fuel" class="block font-semibold text-slate-700 mb-1">${hi ? "खाना बनाने का ईंधन" : "Cooking Fuel"}</label>
              <select id="select-fuel" value=${profile.cooking_fuel} onChange=${(e) => setProfile({ ...profile, cooking_fuel: e.target.value })} class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white">
                <option value="lpg_or_png">${hi ? "LPG / PNG गैस" : "LPG / PNG Gas"}</option>
                <option value="electric_induction">${hi ? "इंडक्शन / बिजली" : "Electric / Induction"}</option>
                <option value="firewood_coal_biomass">${hi ? "लकड़ी / कोयला / उपले" : "Firewood / Coal / Biomass"}</option>
                <option value="kerosene_or_mixed">${hi ? "केरोसीन / मिला-जुला" : "Kerosene / Mixed"}</option>
              </select>
            </div>

            <div>
              <label htmlFor="select-commute" class="block font-semibold text-slate-700 mb-1">${hi ? "सफर का मुख्य साधन" : "Main Commute Mode"}</label>
              <select id="select-commute" value=${profile.commute_mode} onChange=${(e) => setProfile({ ...profile, commute_mode: e.target.value })} class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white">
                <option value="walking">${hi ? "पैदल / साइकिल" : "Walking / Cycling"}</option>
                <option value="two_wheeler">${hi ? "दोपहिया (बाइक/स्कूटर)" : "Two-wheeler (Scooter/Bike)"}</option>
                <option value="public_transit">${hi ? "मेट्रो / बस / ऑटो" : "Public Transit (Metro/Bus)"}</option>
                <option value="car">${hi ? "कार" : "Car"}</option>
                <option value="work_from_home">${hi ? "घर से काम / घर पर रहना" : "Work From Home / Mostly Indoors"}</option>
              </select>
            </div>

            <div>
              <label htmlFor="select-budget" class="block font-semibold text-slate-700 mb-1">${hi ? "उपायों के लिए बजट" : "Budget Level"}</label>
              <select id="select-budget" value=${profile.budget_level} onChange=${(e) => setProfile({ ...profile, budget_level: e.target.value })} class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white">
                <option value="free">${hi ? "केवल मुफ्त उपाय (₹0)" : "Free steps only (₹0 / $0)"}</option>
                <option value="low">${hi ? "कम खर्च (मास्क / DIY फ़िल्टर)" : "Low cost (Masks / DIY filter)"}</option>
                <option value="moderate">${hi ? "मध्यम (HEPA प्यूरीफायर विकल्प)" : "Moderate (Open to HEPA purifier)"}</option>
              </select>
            </div>
          </div>

          <div class="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm pt-2 border-t border-slate-200">
            <div>
              <label htmlFor="input-morning-leave" class="block font-semibold text-slate-700 mb-1">${hi ? "सुबह निकलना" : "Morning Leave"}</label>
              <input
                id="input-morning-leave"
                type="time"
                value=${profile.daily_schedule.morning_leave}
                onChange=${(e) => setProfile({ ...profile, daily_schedule: { ...profile.daily_schedule, morning_leave: e.target.value } })}
                class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white"
              />
            </div>
            <div>
              <label htmlFor="input-evening-return" class="block font-semibold text-slate-700 mb-1">${hi ? "शाम लौटना" : "Evening Return"}</label>
              <input
                id="input-evening-return"
                type="time"
                value=${profile.daily_schedule.evening_return}
                onChange=${(e) => setProfile({ ...profile, daily_schedule: { ...profile.daily_schedule, evening_return: e.target.value } })}
                class="touch-target w-full rounded-xl border border-slate-300 px-3 py-2 bg-white"
              />
            </div>
            <label htmlFor="check-school-run" class="col-span-2 sm:col-span-1 flex items-center gap-2 pt-5 cursor-pointer">
              <input
                id="check-school-run"
                type="checkbox"
                checked=${profile.daily_schedule.school_run}
                onChange=${(e) => setProfile({ ...profile, daily_schedule: { ...profile.daily_schedule, school_run: e.target.checked } })}
                class="h-5 w-5 rounded border-slate-400 text-teal-700"
              />
              <span class="font-semibold text-slate-700">${hi ? "स्कूल ड्रॉप/पिकअप" : "Daily school run"}</span>
            </label>
          </div>
        </section>

        <div class="card-surface p-4 bg-slate-100/70 border-slate-300 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <label htmlFor="check-privacy-consent" class="flex items-start gap-2.5 text-xs text-slate-700 cursor-pointer">
            <input
              id="check-privacy-consent"
              type="checkbox"
              checked=${profile.consent_store_locally}
              onChange=${(e) => setProfile({ ...profile, consent_store_locally: e.target.checked })}
              class="mt-0.5 h-5 w-5 rounded border-slate-400 text-teal-700 shrink-0"
            />
            <span>
              <strong>${hi ? "गोपनीयता सहमति:" : "Privacy first:"}</strong>
              ${hi
                ? " मेरी परिवार व स्वास्थ्य जानकारी केवल इसी डिवाइस में ऑफ़लाइन उपयोग के लिए सेव करें (सर्वर पर कोई व्यक्तिगत डेटा सेव नहीं होता)।"
                : " Save my profile & last plan only on this device for offline access. No sensitive health data is stored on our servers."}
            </span>
          </label>
          <button
            type="submit"
            disabled=${loading}
            class="touch-target shrink-0 px-6 py-3 rounded-xl font-bold text-white bg-teal-700 hover:bg-teal-800 disabled:opacity-60 shadow-sm"
          >
            ${loading ? t.generating : t.generateBtn}
          </button>
        </div>
      </form>
    `;
  }

  window.CLEANAIR_COMPONENTS = window.CLEANAIR_COMPONENTS || {};
  window.CLEANAIR_COMPONENTS.OnboardingForm = OnboardingForm;
})();
