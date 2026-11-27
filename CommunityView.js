/* Community checklist, collective impact tracker, and school/workplace templates */
(function () {
  const { useState } = React;
  const html = htm.bind(React.createElement);

  function CommunityView({ kit, profile, checkedCommunity, onToggleCommunity, collective, onAddCommunityPledge, t }) {
    const { WhyMattersBox } = window.CLEANAIR_COMPONENTS;
    const hi = profile.language === "hi";
    const [copiedKey, setCopiedKey] = useState("");

    function copyText(key, text) {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).catch(() => {});
      }
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(""), 2000);
    }

    if (!kit) return null;

    const checkedCount = Object.values(checkedCommunity).filter(Boolean).length;

    return html`
      <div class="space-y-5">
        <section aria-labelledby="collective-heading" class="card-surface p-4 sm:p-5 bg-gradient-to-br from-sky-50 to-teal-50 border-teal-200 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 id="collective-heading" class="text-lg font-extrabold text-slate-900">🤝 ${t.collectiveTitle}</h2>
            <button
              type="button"
              onClick=${() => copyText("wa", kit.whatsapp_share_summary)}
              class="touch-target px-3 py-1.5 rounded-xl bg-teal-700 text-white text-xs font-bold hover:bg-teal-800"
            >
              ${copiedKey === "wa" ? t.copied : (hi ? "WhatsApp संदेश कॉपी करें" : "Share WhatsApp Alert")}
            </button>
          </div>
          <div class="grid grid-cols-3 gap-2 text-center">
            <div class="bg-white rounded-xl p-3 border border-teal-200">
              <div class="text-2xl font-extrabold text-teal-800">${collective.households + (checkedCount > 0 ? 1 : 0)}</div>
              <div class="text-xs text-slate-600">${hi ? "सक्रिय परिवार" : "Participating Homes"}</div>
            </div>
            <div class="bg-white rounded-xl p-3 border border-teal-200">
              <div class="text-2xl font-extrabold text-teal-800">${collective.actions + checkedCount}</div>
              <div class="text-xs text-slate-600">${hi ? "स्वच्छ कदम पूरे" : "Clean-Air Actions"}</div>
            </div>
            <div class="bg-white rounded-xl p-3 border border-teal-200">
              <div class="text-2xl font-extrabold text-teal-800">${collective.burnsStopped}</div>
              <div class="text-xs text-slate-600">${hi ? "कचरा जलाना रोका" : "Open Burns Stopped"}</div>
            </div>
          </div>
          <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
            <p class="text-xs text-slate-600">
              ${hi ? "जब आपका मोहल्ला या स्कूल कोई कदम पूरा करे, तो यहाँ दर्ज करें।" : "Log a neighborhood pledge when your RWA, school, or street acts together."}
            </p>
            <button
              type="button"
              onClick=${onAddCommunityPledge}
              class="touch-target px-3 py-2 rounded-xl bg-white border border-teal-700 text-teal-900 text-xs font-bold hover:bg-teal-100"
            >
              + ${hi ? "मोहल्ला प्रयास जोड़ें" : "Log Neighborhood Pledge"}
            </button>
          </div>
        </section>

        <section class="space-y-3" aria-labelledby="comm-checklist-heading">
          <h2 id="comm-checklist-heading" class="text-lg font-extrabold text-slate-900">${t.communityTitle} (${kit.city} · AQI ${kit.aqi})</h2>
          ${kit.neighborhood_checklist.map((item) => {
            const isChecked = !!checkedCommunity[item.id];
            const checkId = `comm-check-${item.id}`;
            return html`
              <article key=${item.id} class=${`card-surface p-4 ${isChecked ? "ring-2 ring-teal-500 bg-teal-50/30" : ""}`}>
                <div class="flex items-start gap-3">
                  <input
                    id=${checkId}
                    type="checkbox"
                    checked=${isChecked}
                    onChange=${() => onToggleCommunity(item.id)}
                    aria-label=${item.title}
                    class="mt-1 h-6 w-6 rounded border-slate-400 text-teal-700 cursor-pointer shrink-0"
                  />
                  <div class="flex-1 min-w-0">
                    <div class="text-xs font-bold text-teal-800">${item.audience} · ${item.effort_and_cost}</div>
                    <h3 class="font-bold text-base text-slate-900 mt-0.5">
                      <label htmlFor=${checkId} class="cursor-pointer">${item.title}</label>
                    </h3>
                    <p class="text-sm text-slate-700 mt-1">${item.description}</p>
                    <${WhyMattersBox} why=${item.why_it_matters} t=${t} />
                  </div>
                </div>
              </article>
            `;
          })}
        </section>

        <section class="grid grid-cols-1 gap-4" aria-label="Shareable school and workplace notices">
          <div class="card-surface p-4 space-y-2">
            <div class="flex items-center justify-between gap-2">
              <h3 class="font-bold text-base text-slate-900">🏫 ${t.schoolNoticeTitle}</h3>
              <button
                type="button"
                onClick=${() => copyText("school", kit.school_advisory_template)}
                class="touch-target px-3 py-1.5 rounded-lg bg-slate-100 border border-slate-300 text-xs font-bold hover:bg-slate-200"
              >
                ${copiedKey === "school" ? t.copied : t.copyText}
              </button>
            </div>
            <pre class="whitespace-pre-wrap text-xs bg-slate-50 p-3 rounded-xl border border-slate-200 font-sans text-slate-800">${kit.school_advisory_template}</pre>
          </div>

          <div class="card-surface p-4 space-y-2">
            <div class="flex items-center justify-between gap-2">
              <h3 class="font-bold text-base text-slate-900">🏢 ${t.workNoticeTitle}</h3>
              <button
                type="button"
                onClick=${() => copyText("work", kit.workplace_advisory_template)}
                class="touch-target px-3 py-1.5 rounded-lg bg-slate-100 border border-slate-300 text-xs font-bold hover:bg-slate-200"
              >
                ${copiedKey === "work" ? t.copied : t.copyText}
              </button>
            </div>
            <pre class="whitespace-pre-wrap text-xs bg-slate-50 p-3 rounded-xl border border-slate-200 font-sans text-slate-800">${kit.workplace_advisory_template}</pre>
          </div>
          <span class="sr-only" aria-live="polite">${copiedKey ? t.copied : ""}</span>
        </section>
      </div>
    `;
  }

  window.CLEANAIR_COMPONENTS = window.CLEANAIR_COMPONENTS || {};
  window.CLEANAIR_COMPONENTS.CommunityView = CommunityView;
})();
