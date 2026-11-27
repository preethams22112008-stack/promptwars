const CACHE_NAME = "cleanair-companion-v2";
const ASSETS = [
  "/",
  "/manifest.json",
  "/static/styles.css",
  "/static/i18n.js",
  "/static/personas.js",
  "/static/engine.js",
  "/static/components/ui.js",
  "/static/components/OnboardingForm.js",
  "/static/components/DailyPlanView.js",
  "/static/components/WhatIfSimulatorView.js",
  "/static/components/ChatView.js",
  "/static/components/CommunityView.js",
  "/static/app.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.pathname.startsWith("/api/")) {
    event.respondWith(
      fetch(event.request).catch(() =>
        new Response(JSON.stringify({ offline: true }), {
          status: 503,
          headers: { "Content-Type": "application/json" }
        })
      )
    );
    return;
  }

  event.respondWith(
    caches.match(event.request).then((cached) => {
      return (
        cached ||
        fetch(event.request).then((resp) => {
          if (resp && resp.status === 200 && event.request.method === "GET") {
            const copy = resp.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
          }
          return resp;
        })
      );
    }).catch(() => caches.match("/"))
  );
});
