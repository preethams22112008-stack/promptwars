/* Grounded conversational Q&A assistant with medical red-flag safety */
(function () {
  const { useState } = React;
  const html = htm.bind(React.createElement);

  function ChatView({ profile, aq, plan, t }) {
    const { WhyMattersBox } = window.CLEANAIR_COMPONENTS;
    const hi = profile.language === "hi";
    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState("");
    const [sending, setSending] = useState(false);

    const starterQuestions = hi
      ? [
          "क्या आज मेरे 5 साल के बच्चे का बाहर साइकिल चलाना सुरक्षित है?",
          "आज खिड़कियाँ कब खोलनी चाहिए?",
          "क्या घर के पौधे स्मॉग को साफ करते हैं?",
          "अगर किसी को सीने में दर्द या सांस लेने में तकलीफ हो तो क्या करें?"
        ]
      : [
          "Is it safe for my 5-year-old to cycle today?",
          "When can I safely open windows today?",
          "Do indoor plants clean winter smog?",
          "Which mask should my family wear for commuting?"
        ];

    async function sendQuestion(qText) {
      const trimmed = (qText || "").trim();
      if (!trimmed || !aq) return;
      const nextMsgs = [...messages, { role: "user", content: trimmed }];
      setMessages(nextMsgs);
      setInput("");
      setSending(true);
      try {
        let data = null;
        if (!window.__CLEANAIR_STATIC_ONLY__) {
          const res = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              question: trimmed,
              profile,
              air_quality: aq,
              latest_plan: plan,
              history: nextMsgs.map((m) => ({ role: m.role, content: m.content }))
            })
          });
          if (res.ok) data = await res.json();
        }
        if (!data && window.CLEANAIR_ENGINE) {
          data = window.CLEANAIR_ENGINE.buildChatReply({ question: trimmed, profile, air_quality: aq });
        }
        if (!data) throw new Error("Chat request failed");
        setMessages([...nextMsgs, { role: "assistant", content: data.answer, meta: data }]);
      } catch (_) {
        if (window.CLEANAIR_ENGINE) {
          const data = window.CLEANAIR_ENGINE.buildChatReply({ question: trimmed, profile, air_quality: aq });
          setMessages([...nextMsgs, { role: "assistant", content: data.answer, meta: data }]);
        } else {
          setMessages([
            ...nextMsgs,
            {
              role: "assistant",
              content: hi
                ? "अभी नेटवर्क ऑफ़लाइन है। कृपया 'आज का प्लान' टैब में पहले से सहेजे गए उपाय देखें।"
                : "You appear to be offline right now. Please check your saved Daily Plan tab for today's guidance."
            }
          ]);
        }
      } finally {
        setSending(false);
      }
    }

    return html`
      <div class="space-y-4">
        <section class="card-surface p-4 sm:p-5" aria-labelledby="chat-heading">
          <h2 id="chat-heading" class="text-lg font-extrabold text-slate-900">${t.chatTitle}</h2>
          <p class="text-xs text-slate-600 mt-0.5">${t.chatSubtitle}</p>
          ${aq && html`
            <div class="mt-2 inline-flex items-center gap-2 text-xs font-semibold px-3 py-1 rounded-full bg-teal-50 text-teal-900 border border-teal-200">
              ${aq.city}: AQI ${aq.aqi} (${aq.aqi_band}) · PM2.5 ${aq.pm25_ugm3} µg/m³
            </div>
          `}

          <div class="mt-3 flex flex-wrap gap-2" role="group" aria-label="Suggested questions">
            ${starterQuestions.map((q) => html`
              <button
                key=${q}
                type="button"
                onClick=${() => sendQuestion(q)}
                class="touch-target text-left text-xs font-semibold px-3 py-2 rounded-xl bg-slate-100 hover:bg-teal-50 border border-slate-300 text-slate-800"
              >
                ${q}
              </button>
            `)}
          </div>
        </section>

        <div class="space-y-3" role="log" aria-live="polite" aria-label="Conversation">
          ${messages.map((m, idx) => html`
            <div
              key=${idx}
              class=${`p-4 rounded-2xl ${
                m.role === "user"
                  ? "bg-teal-700 text-white ml-6 sm:ml-16"
                  : "card-surface mr-2 sm:mr-10"
              }`}
            >
              ${m.meta && m.meta.medical_red_flag_triggered && html`
                <div role="alert" class="mb-2 p-2.5 rounded-xl bg-rose-100 border-2 border-rose-500 text-rose-950 text-xs font-bold">
                  🚨 ${hi ? "आपातकालीन चिकित्सा चेतावनी" : "URGENT MEDICAL SAFETY NOTICE"}
                </div>
              `}
              <p class="text-sm whitespace-pre-line">${m.content}</p>
              ${m.meta && m.meta.action_tips && m.meta.action_tips.length > 0 && html`
                <ul class="mt-2 list-disc list-inside text-xs text-slate-700 space-y-1">
                  ${m.meta.action_tips.map((tip, i) => html`<li key=${i}>${tip}</li>`)}
                </ul>
              `}
              ${m.meta && m.meta.why_it_matters && html`
                <${WhyMattersBox} why=${m.meta.why_it_matters} t=${t} />
              `}
              ${m.meta && m.meta.sources_cited && m.meta.sources_cited.length > 0 && html`
                <div class="mt-2 text-[11px] text-slate-500">
                  ${t.source}: ${m.meta.sources_cited.join(" · ")}
                </div>
              `}
            </div>
          `)}
        </div>

        <form
          onSubmit=${(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          class="flex gap-2 sticky bottom-2 bg-slate-50/95 p-2 rounded-2xl border border-slate-200 shadow-sm"
        >
          <label htmlFor="chat-question-input" class="sr-only">${t.chatPlaceholder}</label>
          <input
            id="chat-question-input"
            type="text"
            value=${input}
            onChange=${(e) => setInput(e.target.value)}
            placeholder=${t.chatPlaceholder}
            class="touch-target flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
          />
          <button
            type="submit"
            disabled=${sending || !input.trim()}
            class="touch-target px-5 py-2 rounded-xl bg-teal-700 hover:bg-teal-800 text-white font-bold text-sm disabled:opacity-50"
          >
            ${sending ? "..." : t.send}
          </button>
        </form>
      </div>
    `;
  }

  window.CLEANAIR_COMPONENTS = window.CLEANAIR_COMPONENTS || {};
  window.CLEANAIR_COMPONENTS.ChatView = ChatView;
})();
