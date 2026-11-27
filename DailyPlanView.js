/* Daily personalized action plan view */
(function () {
  const { useState } = React;
  const html = htm.bind(React.createElement);

  function DailyPlanView({ plan, aq, checkedIndoor, onToggleIndoor, t }) {
    if (!plan) return null;
    const { RecommendationCard, AqiSnapshotCard } = window.CLEANAIR_COMPONENTS;
    const [timelineTab, setTimelineTab] = useState("morning");
    const lang = plan.language || "en";

    return html`
      <div class="space-y-5">
        <${AqiSnapshotCard} aq=${aq} snapshot=${plan.air_snapshot} t=${t} />

        <section class="space-y-3" aria-labelledby="top3-heading">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 id="top3-heading" class="text-lg font-extrabold text-slate-900">1. ${t.top3Title}</h2>
            <span class="text-xs px-2.5 py-1 rounded-full bg-slate-200 text-slate-700 font-semibold">
              Mode: ${plan.generation_mode === "grounded_fallback" ? "Evidence Engine" : plan.model_used}
            </span>
          </div>
          <div class="grid grid-cols-1 gap-3">
            ${plan.top_3_priorities.map((item) => html`
              <${RecommendationCard} key=${item.id} item=${item} lang=${lang} t=${t} />
            `)}
          </div>
        </section>

        <section class="card-surface p-4 sm:p-5 space-y-3" aria-labelledby="timeline-heading">
          <h2 id="timeline-heading" class="text-lg font-extrabold text-slate-900">2. ${t.timelineTitle}</h2>
          <div class="p-3 rounded-xl bg-teal-50 border border-teal-200 text-sm text-teal-950 font-medium">
            🕒 ${plan.timeline.best_outdoor_window}
          </div>
          <div class="grid grid-cols-3 gap-2" role="tablist" aria-label="Time of day actions">
            ${[
              ["morning", `🌅 ${t.morning}`],
              ["daytime", `☀ ${t.daytime}`],
              ["evening", `🌆 ${t.evening}`]
            ].map(([k, lbl]) => html`
              <button
                key=${k}
                type="button"
                role="tab"
                aria-selected=${timelineTab === k}
                onClick=${() => setTimelineTab(k)}
                class=${`touch-target px-3 py-2 rounded-xl text-sm font-bold border transition ${
                  timelineTab === k
                    ? "bg-teal-700 text-white border-teal-800"
                    : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
                }`}
              >
                ${lbl}
              </button>
            `)}
          </div>
          <div class="space-y-3 pt-1" role="tabpanel" aria-label=${timelineTab}>
            ${(plan.timeline[timelineTab] || []).map((item) => html`
              <${RecommendationCard} key=${item.id} item=${item} lang=${lang} t=${t} />
            `)}
          </div>
        </section>

        <section class="space-y-3" aria-labelledby="commute-heading">
          <h2 id="commute-heading" class="text-lg font-extrabold text-slate-900">3. ${t.commuteTitle}</h2>
          <div class="grid grid-cols-1 gap-3">
            ${plan.commute_and_mask_guidance.map((item) => html`
              <${RecommendationCard} key=${item.id} item=${item} lang=${lang} t=${t} />
            `)}
          </div>
        </section>

        <section class="space-y-4" aria-labelledby="indoor-heading">
          <h2 id="indoor-heading" class="text-lg font-extrabold text-slate-900">4. ${t.indoorTitle}</h2>

          <div class="space-y-2.5">
            <h3 class="text-sm font-bold uppercase tracking-wide text-teal-800">★ ${t.tierFree}</h3>
            ${plan.indoor_air_checklist.free.map((item) => html`
              <${RecommendationCard}
                key=${item.id}
                item=${item}
                lang=${lang}
                t=${t}
                checkable=${true}
                checked=${!!checkedIndoor[item.id]}
                onToggle=${() => onToggleIndoor(item.id)}
              />
            `)}
          </div>

          <div class="space-y-2.5">
            <h3 class="text-sm font-bold uppercase tracking-wide text-amber-800">${t.tierLow}</h3>
            ${plan.indoor_air_checklist.low_cost.map((item) => html`
              <${RecommendationCard}
                key=${item.id}
                item=${item}
                lang=${lang}
                t=${t}
                checkable=${true}
                checked=${!!checkedIndoor[item.id]}
                onToggle=${() => onToggleIndoor(item.id)}
              />
            `)}
          </div>

          <div class="space-y-2.5">
            <h3 class="text-sm font-bold uppercase tracking-wide text-slate-700">${t.tierPurchase}</h3>
            ${plan.indoor_air_checklist.purchase.map((item) => html`
              <${RecommendationCard}
                key=${item.id}
                item=${item}
                lang=${lang}
                t=${t}
                checkable=${true}
                checked=${!!checkedIndoor[item.id]}
                onToggle=${() => onToggleIndoor(item.id)}
              />
            `)}
          </div>
        </section>

        <section class="space-y-3" aria-labelledby="swap-heading">
          <h2 id="swap-heading" class="text-lg font-extrabold text-slate-900">5. ${t.swapTitle}</h2>
          <${RecommendationCard} item=${plan.sustainable_swap_of_the_week} lang=${lang} t=${t} />
        </section>

        <section aria-labelledby="impact-heading" class="card-surface p-5 bg-gradient-to-br from-teal-50 to-emerald-50 border-teal-200 space-y-2">
          <h2 id="impact-heading" class="text-lg font-extrabold text-teal-950">6. ${t.impactTitle}</h2>
          <p class="text-sm text-slate-800">${plan.your_impact_today.summary}</p>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1 text-sm">
            <div class="bg-white p-3 rounded-xl border border-teal-200">
              <div class="text-xs font-semibold text-teal-800">Estimated Reduction</div>
              <div class="font-bold text-slate-900">${plan.your_impact_today.estimated_exposure_reduction_range}</div>
            </div>
            <div class="bg-white p-3 rounded-xl border border-teal-200">
              <div class="text-xs font-semibold text-teal-800">WHO Context</div>
              <div class="text-xs text-slate-700 mt-0.5">${plan.your_impact_today.who_context_note}</div>
            </div>
          </div>
          <p class="text-sm font-medium text-teal-900 pt-1">${plan.your_impact_today.encouragement_note}</p>
        </section>

        <section aria-label=${t.medicalTitle} class="card-surface p-4 bg-rose-50/60 border-rose-200 text-xs text-rose-950 space-y-1.5">
          <div class="font-bold">⚕ ${t.medicalTitle}</div>
          <p>${plan.medical_safety_note}</p>
          <div class="pt-1 text-slate-600">
            <strong>${t.sourcesTitle}:</strong> ${plan.sources_cited.join(" · ")}
          </div>
        </section>
      </div>
    `;
  }

  window.CLEANAIR_COMPONENTS = window.CLEANAIR_COMPONENTS || {};
  window.CLEANAIR_COMPONENTS.DailyPlanView = DailyPlanView;
})();
