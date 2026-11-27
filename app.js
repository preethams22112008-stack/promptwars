/* CleanAir Companion root React application shell */
(function () {
  const { useState, useEffect, useMemo } = React;
  const html = htm.bind(React.createElement);

  const STORAGE_KEYS = {
    PROFILE: "cleanair_profile_v1",
    PLAN: "cleanair_last_plan_v1",
    AQI: "cleanair_last_aqi_v1",
    COMMUNITY: "cleanair_community_v1",
    CHECKED_INDOOR: "cleanair_checked_indoor_v1",
    COLLECTIVE: "cleanair_collective_v1"
  };

  const DEFAULT_PROFILE = window.CLEANAIR_PERSONAS[0].profile;

  function loadStorage(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch (_) {
      return fallback;
    }
  }

  function saveStorage(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (_) {}
  }

  function App() {
    const {
      OnboardingForm,
      DailyPlanView,
      WhatIfSimulatorView,
      ChatView,
      CommunityView
    } = window.CLEANAIR_COMPONENTS;

    const [profile, setProfile] = useState(() => loadStorage(STORAGE_KEYS.PROFILE, DEFAULT_PROFILE));
    const [aq, setAq] = useState(() => loadStorage(STORAGE_KEYS.AQI, null));
    const [plan, setPlan] = useState(() => loadStorage(STORAGE_KEYS.PLAN, null));
    const [communityKit, setCommunityKit] = useState(() => loadStorage(STORAGE_KEYS.COMMUNITY, null));
    const [checkedIndoor, setCheckedIndoor] = useState(() => loadStorage(STORAGE_KEYS.CHECKED_INDOOR, {}));
    const [checkedCommunity, setCheckedCommunity] = useState({});
    const [collective, setCollective] = useState(() =>
      loadStorage(STORAGE_KEYS.COLLECTIVE, { households: 18, actions: 47, burnsStopped: 6 })
    );
    const [activeTab, setActiveTab] = useState(() => (loadStorage(STORAGE_KEYS.PLAN, null) ? "plan" : "setup"));
    const [loading, setLoading] = useState(false);
    const [errorMsg, setErrorMsg] = useState("");
    const [gpsStatus, setGpsStatus] = useState("");
    const [isOffline, setIsOffline] = useState(!navigator.onLine);

    const t = useMemo(() => window.CLEANAIR_I18N[profile.language] || window.CLEANAIR_I18N.en, [profile.language]);

    useEffect(() => {
      document.documentElement.lang = profile.language || "en";
    }, [profile.language]);

    useEffect(() => {
      const goOnline = () => setIsOffline(false);
      const goOffline = () => setIsOffline(true);
      window.addEventListener("online", goOnline);
      window.addEventListener("offline", goOffline);
      return () => {
        window.removeEventListener("online", goOnline);
        window.removeEventListener("offline", goOffline);
      };
    }, []);

    useEffect(() => {
      if (profile.consent_store_locally) {
        saveStorage(STORAGE_KEYS.PROFILE, profile);
      } else {
        try {
          localStorage.removeItem(STORAGE_KEYS.PROFILE);
          localStorage.removeItem(STORAGE_KEYS.PLAN);
          localStorage.removeItem(STORAGE_KEYS.AQI);
        } catch (_) {}
      }
    }, [profile]);

    async function buildAll(targetProfile) {
      setLoading(true);
      setErrorMsg("");
      try {
        const params = new URLSearchParams({
          city: targetProfile.city,
          lang: targetProfile.language
        });
        if (targetProfile.neighborhood) params.set("neighborhood", targetProfile.neighborhood);
        if (targetProfile.latitude != null && targetProfile.longitude != null) {
          params.set("lat", String(targetProfile.latitude));
          params.set("lon", String(targetProfile.longitude));
        }

        let aqData = null;
        if (!window.__CLEANAIR_STATIC_ONLY__) {
          try {
            const aqRes = await fetch(`/api/air-quality?${params.toString()}`);
            if (aqRes.ok) aqData = await aqRes.json();
          } catch (_) {}
        }

        if (!aqData && window.CLEANAIR_ENGINE) {
          aqData = await window.CLEANAIR_ENGINE.fetchLiveAirQuality(
            targetProfile.city,
            targetProfile.neighborhood,
            targetProfile.latitude,
            targetProfile.longitude,
            targetProfile.language
          );
        }
        if (!aqData) throw new Error("AQI fetch failed");
        setAq(aqData);
        saveStorage(STORAGE_KEYS.AQI, aqData);

        let planData = null;
        let commData = null;
        if (!window.__CLEANAIR_STATIC_ONLY__) {
          try {
            const [planRes, commRes] = await Promise.all([
              fetch("/api/plan", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ profile: targetProfile, air_quality: aqData })
              }),
              fetch(`/api/community?lang=${targetProfile.language}`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(aqData)
              })
            ]);
            if (planRes.ok) planData = await planRes.json();
            if (commRes.ok) commData = await commRes.json();
          } catch (_) {}
        }

        if (!planData && window.CLEANAIR_ENGINE) {
          planData = window.CLEANAIR_ENGINE.buildPlan(targetProfile, aqData);
        }
        if (!commData && window.CLEANAIR_ENGINE) {
          commData = window.CLEANAIR_ENGINE.buildCommunityKit(aqData, targetProfile.language);
        }
        if (!planData) throw new Error("Plan generation failed");

        setPlan(planData);
        saveStorage(STORAGE_KEYS.PLAN, planData);
        if (commData) {
          setCommunityKit(commData);
          saveStorage(STORAGE_KEYS.COMMUNITY, commData);
        }
        setActiveTab("plan");
      } catch (_) {
        setErrorMsg(
          plan ? t.offlineBanner : "Could not reach the server. Please check your connection or retry."
        );
      } finally {
        setLoading(false);
      }
    }

    function handleLanguageSwitch(nextLang) {
      const updated = { ...profile, language: nextLang };
      setProfile(updated);
      if (plan) buildAll(updated);
    }

    function handleSelectPersona(personaObj) {
      const next = { ...personaObj.profile, language: profile.language };
      setProfile(next);
      buildAll(next);
    }

    function handleDetectGps() {
      if (!navigator.geolocation) {
        setGpsStatus("Geolocation is not supported in this browser.");
        return;
      }
      setGpsStatus("Detecting coordinates...");
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const lat = Number(pos.coords.latitude.toFixed(4));
          const lon = Number(pos.coords.longitude.toFixed(4));
          setProfile((prev) => ({
            ...prev,
            latitude: lat,
            longitude: lon,
            neighborhood: prev.neighborhood || `GPS (${lat}, ${lon})`
          }));
          setGpsStatus(`Location locked (${lat}, ${lon})`);
        },
        () => setGpsStatus("Location permission skipped; enter your city name directly."),
        { timeout: 6000 }
      );
    }

    function toggleIndoor(id) {
      const next = { ...checkedIndoor, [id]: !checkedIndoor[id] };
      setCheckedIndoor(next);
      saveStorage(STORAGE_KEYS.CHECKED_INDOOR, next);
    }

    function addCollectivePledge() {
      const next = {
        households: collective.households + 1,
        actions: collective.actions + 3,
        burnsStopped: collective.burnsStopped + 1
      };
      setCollective(next);
      saveStorage(STORAGE_KEYS.COLLECTIVE, next);
    }

    useEffect(() => {
      if (!plan && navigator.onLine) buildAll(profile);
    }, []);

    return html`
      <div class="min-h-screen flex flex-col">
        <a href="#main-content" class="skip-link">Skip to main content</a>
        <header class="bg-teal-800 text-white shadow-sm">
          <div class="max-w-4xl mx-auto px-4 py-3.5 flex flex-col gap-3">
            <div class="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h1 class="text-xl font-extrabold tracking-tight flex items-center gap-2">
                  <span>🌿 ${t.appName}</span>
                </h1>
                <p class="text-xs text-teal-100">${t.tagline}</p>
              </div>
              <div class="inline-flex rounded-xl bg-teal-900/70 p-1 border border-teal-600" role="group" aria-label="Language switcher">
                <button
                  type="button"
                  aria-pressed=${profile.language === "en"}
                  onClick=${() => handleLanguageSwitch("en")}
                  class=${`touch-target px-3 py-1 rounded-lg text-xs font-bold ${
                    profile.language === "en" ? "bg-white text-teal-900" : "text-teal-100"
                  }`}
                >
                  English
                </button>
                <button
                  type="button"
                  aria-pressed=${profile.language === "hi"}
                  onClick=${() => handleLanguageSwitch("hi")}
                  class=${`touch-target px-3 py-1 rounded-lg text-xs font-bold ${
                    profile.language === "hi" ? "bg-white text-teal-900" : "text-teal-100"
                  }`}
                >
                  हिन्दी
                </button>
              </div>
            </div>

            <div class="flex flex-wrap items-center gap-1.5 text-xs" role="group" aria-label=${t.demoPersonasLabel}>
              <span class="text-teal-100 font-semibold mr-1">${t.demoPersonasLabel}</span>
              ${window.CLEANAIR_PERSONAS.map((p) => html`
                <button
                  key=${p.id}
                  type="button"
                  onClick=${() => handleSelectPersona(p)}
                  class="px-2.5 py-1.5 rounded-lg bg-teal-700/80 hover:bg-teal-600 border border-teal-500 text-white font-medium"
                >
                  ${profile.language === "hi" ? p.label_hi : p.label_en}
                </button>
              `)}
            </div>
          </div>
        </header>

        ${(isOffline || errorMsg) && html`
          <div role="status" aria-live="polite" class="bg-amber-100 border-b border-amber-300 text-amber-950 text-xs font-semibold px-4 py-2 text-center">
            ⚠ ${errorMsg || t.offlineBanner}
          </div>
        `}

        <nav aria-label="Primary sections" class="bg-white border-b border-slate-200 sticky top-0 z-20">
          <div class="max-w-4xl mx-auto px-2 py-2 grid grid-cols-5 gap-1" role="tablist">
            ${[
              ["setup", t.tabs.setup],
              ["plan", t.tabs.plan],
              ["simulator", t.tabs.simulator],
              ["chat", t.tabs.chat],
              ["community", t.tabs.community]
            ].map(([tabKey, label]) => html`
              <button
                key=${tabKey}
                type="button"
                role="tab"
                aria-selected=${activeTab === tabKey}
                onClick=${() => setActiveTab(tabKey)}
                disabled=${tabKey !== "setup" && !plan && !aq}
                class=${`touch-target px-1.5 py-2 rounded-xl text-[11px] sm:text-sm font-bold transition truncate ${
                  activeTab === tabKey
                    ? "bg-teal-700 text-white shadow-sm"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200 disabled:opacity-40"
                }`}
              >
                ${label}
              </button>
            `)}
          </div>
        </nav>

        <main id="main-content" class="flex-1 max-w-4xl w-full mx-auto px-3 sm:px-4 py-5" role="tabpanel">
          ${activeTab === "setup" && html`
            <${OnboardingForm}
              profile=${profile}
              setProfile=${setProfile}
              onSubmit=${buildAll}
              loading=${loading}
              onDetectGps=${handleDetectGps}
              gpsStatus=${gpsStatus}
              t=${t}
            />
          `}
          ${activeTab === "plan" && html`
            <${DailyPlanView}
              plan=${plan}
              aq=${aq}
              checkedIndoor=${checkedIndoor}
              onToggleIndoor=${toggleIndoor}
              t=${t}
            />
          `}
          ${activeTab === "simulator" && html`
            <${WhatIfSimulatorView} profile=${profile} aq=${aq} t=${t} />
          `}
          ${activeTab === "chat" && html`
            <${ChatView} profile=${profile} aq=${aq} plan=${plan} t=${t} />
          `}
          ${activeTab === "community" && html`
            <${CommunityView}
              kit=${communityKit}
              profile=${profile}
              checkedCommunity=${checkedCommunity}
              onToggleCommunity=${(id) => setCheckedCommunity((prev) => ({ ...prev, [id]: !prev[id] }))}
              collective=${collective}
              onAddCommunityPledge=${addCollectivePledge}
              t=${t}
            />
          `}
        </main>
      </div>
    `;
  }

  ReactDOM.createRoot(document.getElementById("root")).render(html`<${App} />`);
})();
