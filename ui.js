/* Shared accessible UI primitives for CleanAir Companion */
(function () {
  const { useState } = React;
  const html = htm.bind(React.createElement);

  function aqiBadgeMeta(token) {
    const map = {
      good: { symbol: "✓", cls: "aqi-good", label: "Low Risk" },
      moderate: { symbol: "◐", cls: "aqi-moderate", label: "Mild Caution" },
      usg: { symbol: "▲", cls: "aqi-usg", label: "Protect Sensitive Groups" },
      unhealthy: { symbol: "◆", cls: "aqi-unhealthy", label: "Unhealthy Air" },
      very_unhealthy: { symbol: "⬢", cls: "aqi-very_unhealthy", label: "Heavy Smog" },
      hazardous: { symbol: "⚠", cls: "aqi-hazardous", label: "Severe / Stay Indoors" }
    };
    return map[token] || map.unhealthy;
  }

  function costBadge(tier, lang) {
    const hi = lang === "hi";
    if (tier === "free") {
      return { text: hi ? "मुफ्त (₹0)" : "FREE", cls: "bg-teal-100 text-teal-900 border border-teal-300" };
    }
    if (tier === "low") {
      return { text: hi ? "कम खर्च" : "LOW COST", cls: "bg-amber-100 text-amber-900 border border-amber-300" };
    }
    return { text: hi ? "खरीद (वैकल्पिक)" : "PURCHASE", cls: "bg-slate-200 text-slate-800 border border-slate-300" };
  }

  function confidenceBadge(level) {
    if (level === "High") return "bg-emerald-100 text-emerald-900 border border-emerald-300";
    if (level === "Medium") return "bg-sky-100 text-sky-900 border border-sky-300";
    return "bg-slate-100 text-slate-800 border border-slate-300";
  }

  function WhyMattersBox({ why, t, defaultOpen = false }) {
    const [open, setOpen] = useState(defaultOpen);
    if (!why) return null;
    return html`
      <div class="mt-3 border-t border-slate-200 pt-2">
        <button
          type="button"
          onClick=${() => setOpen(!open)}
          aria-expanded=${open}
          class="touch-target w-full flex items-center justify-between text-left text-sm font-semibold text-teal-800 hover:text-teal-950 py-1.5 px-2 rounded-lg bg-teal-50/70"
        >
          <span>ℹ ${t.whyMatters} (${t.confidence}: ${why.confidence})</span>
          <span aria-hidden="true" class="text-xs font-bold px-2 py-0.5 rounded bg-white border border-teal-200">
            ${open ? "▲" : "▼"}
          </span>
        </button>
        ${open && html`
          <div class="mt-2 p-3 rounded-xl bg-slate-50 border border-slate-200 text-sm space-y-2">
            <div>
              <span class="font-semibold text-slate-800">${t.whatItDoes}: </span>
              <span class="text-slate-700">${why.what_it_does}</span>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <span class="font-semibold text-slate-800">${t.estimatedEffect}:</span>
              <span class=${`text-xs font-bold px-2 py-0.5 rounded-full ${confidenceBadge(why.confidence)}`}>
                ${t.confidence}: ${why.confidence}
              </span>
            </div>
            <p class="text-slate-700">${why.estimated_effect}</p>
            <p class="text-xs italic text-slate-500">${why.estimate_note}</p>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1 text-xs">
              <div class="bg-white p-2 rounded-lg border border-slate-200">
                <strong class="text-slate-700">${t.whoBenefits}:</strong>
                <div class="text-slate-600 mt-0.5">${why.who_benefits_most}</div>
              </div>
              <div class="bg-white p-2 rounded-lg border border-slate-200">
                <strong class="text-slate-700">${t.effortCost}:</strong>
                <div class="text-slate-600 mt-0.5">${why.effort_and_cost}</div>
              </div>
            </div>
            <div class="text-xs text-slate-500">
              <strong>${t.source}:</strong> ${why.source_citation}
            </div>
          </div>
        `}
      </div>
    `;
  }

  function RecommendationCard({ item, lang, t, checkable, checked, onToggle }) {
    const badge = costBadge(item.cost_tier, lang);
    const inputId = `rec-check-${item.id}`;
    return html`
      <article class=${`card-surface p-4 transition ${checked ? "ring-2 ring-teal-500 bg-teal-50/30" : ""}`}>
        <div class="flex items-start gap-3">
          ${checkable && html`
            <input
              id=${inputId}
              type="checkbox"
              checked=${!!checked}
              onChange=${onToggle}
              aria-label=${item.title}
              class="mt-1 h-6 w-6 rounded border-slate-400 text-teal-700 cursor-pointer shrink-0"
            />
          `}
          <div class="flex-1 min-w-0">
            <div class="flex flex-wrap items-center gap-2 mb-1.5">
              <span class=${`text-xs font-bold px-2.5 py-0.5 rounded-full ${badge.cls}`}>
                ${badge.text}
              </span>
              ${item.time_window && html`
                <span class="text-xs font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 border border-slate-200">
                  🕒 ${item.time_window}
                </span>
              `}
            </div>
            <h4 class=${`font-bold text-base text-slate-900 ${checked ? "line-through text-slate-500" : ""}`}>
              ${checkable
                ? html`<label htmlFor=${inputId} class="cursor-pointer">${item.title}</label>`
                : item.title}
            </h4>
            <p class="text-sm text-slate-700 mt-1">${item.action}</p>
            <${WhyMattersBox} why=${item.why_it_matters} t=${t} />
          </div>
        </div>
      </article>
    `;
  }

  function AqiSnapshotCard({ aq, snapshot, t }) {
    if (!aq) return null;
    const meta = aqiBadgeMeta(aq.color_token);
    const maxHourly = Math.max(100, ...(aq.hourly_outlook || []).map((h) => h.aqi));

    return html`
      <section aria-label="Live Air Quality Snapshot" class=${`rounded-2xl p-4 sm:p-5 ${meta.cls}`}>
        <div class="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <div class="flex items-center gap-2 text-xs font-bold uppercase tracking-wide opacity-90">
              <span>${meta.symbol} ${meta.label}</span>
              <span aria-hidden="true">·</span>
              <span>${aq.city}${aq.neighborhood ? `, ${aq.neighborhood}` : ""}</span>
            </div>
            <div class="flex items-baseline gap-3 mt-1">
              <span class="text-4xl sm:text-5xl font-extrabold tracking-tight">${aq.aqi}</span>
              <div>
                <div class="text-lg font-bold leading-tight">${aq.aqi_band_local || aq.aqi_band}</div>
                <div class="text-xs opacity-90">
                  Main: <strong>${aq.main_pollutant}</strong> · PM2.5: ${aq.pm25_ugm3} µg/m³ · PM10: ${aq.pm10_ugm3} µg/m³
                </div>
              </div>
            </div>
          </div>
          <div class="bg-white/80 text-slate-800 rounded-xl p-3 text-xs space-y-1 border border-black/10 shrink-0">
            <div><strong>WHO 24h comparison:</strong> ${aq.who_pm25_ratio}× guideline (15 µg/m³)</div>
            <div><strong>Weather:</strong> ${aq.temperature_c}°C · ${aq.humidity_pct}% RH · Wind ${aq.wind_kmh} km/h ${aq.wind_direction}</div>
            <div><strong>Winter inversion risk:</strong> ${aq.inversion_risk}</div>
          </div>
        </div>

        <p class="mt-3 text-sm font-medium bg-white/75 text-slate-900 rounded-xl p-3 border border-black/10">
          ${snapshot ? snapshot.plain_language_meaning : aq.band_meaning}
          ${snapshot && snapshot.inversion_note ? ` ${snapshot.inversion_note}` : ""}
        </p>

        ${aq.hourly_outlook && aq.hourly_outlook.length > 0 && html`
          <div class="mt-3 bg-white/80 text-slate-800 rounded-xl p-3 border border-black/10">
            <div class="text-xs font-bold uppercase tracking-wide text-slate-600 mb-2">
              Hourly AQI Pattern Today (Best Window Check)
            </div>
            <div class="grid grid-cols-4 sm:grid-cols-6 gap-2 items-end" role="list" aria-label="Hourly AQI forecast">
              ${aq.hourly_outlook.map((pt) => {
                const hPct = Math.max(18, Math.round((pt.aqi / maxHourly) * 100));
                return html`
                  <div key=${pt.time} role="listitem" class="flex flex-col items-center text-xs">
                    <span class="font-bold text-slate-700 mb-1">${pt.aqi}</span>
                    <div class="w-full h-12 bg-slate-200 rounded-md flex items-end overflow-hidden" aria-hidden="true">
                      <div class="w-full bg-teal-700 rounded-t" style=${{ height: `${hPct}%` }}></div>
                    </div>
                    <span class="mt-1 text-[11px] text-slate-600">${pt.time}</span>
                  </div>
                `;
              })}
            </div>
          </div>
        `}

        <div class="mt-2 text-[11px] opacity-85 flex flex-wrap justify-between gap-2">
          <span>Source: ${aq.source}</span>
          ${aq.is_fallback && html`<span role="status" class="font-bold">⚠ ${t.fallbackBanner}</span>`}
        </div>
      </section>
    `;
  }

  window.CLEANAIR_COMPONENTS = window.CLEANAIR_COMPONENTS || {};
  window.CLEANAIR_COMPONENTS.WhyMattersBox = WhyMattersBox;
  window.CLEANAIR_COMPONENTS.RecommendationCard = RecommendationCard;
  window.CLEANAIR_COMPONENTS.AqiSnapshotCard = AqiSnapshotCard;
})();
