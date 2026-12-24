const CACHE_NAME = "meettime-pwa-v7";
const STATIC_ASSETS = [
  "./",
  "./index.html",
  "./styles.css",
  "./script.js",
  "./manifest.webmanifest",
  "./icon.png",
  "./icon-192.png",
  "./icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS)).catch(() => {})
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

// Network-first for static files; bypass cache completely for /api/*
self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return;

  event.respondWith(
    fetch(event.request)
      .then((response) => {
        if (response && response.status === 200) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
        }
        return response;
      })
      .catch(() => caches.match(event.request).then((c) => c || caches.match("./index.html")))
  );
});

// Handle real Web Push messages (fires even when app is closed / removed from Recents)
self.addEventListener("push", (event) => {
  let payload = {
    title: "MeetTime Reminder",
    body: "Your meeting is starting soon — tap to join.",
    url: "",
    tag: "meettime-push"
  };

  if (event.data) {
    try {
      payload = { ...payload, ...event.data.json() };
    } catch {
      payload.body = event.data.text() || payload.body;
    }
  }

  const options = {
    body: payload.body,
    icon: "./icon-192.png",
    badge: "./icon-192.png",
    tag: payload.tag || "meettime-push",
    renotify: true,
    requireInteraction: true,
    silent: false,
    vibrate: [300, 120, 300, 120, 300],
    timestamp: Date.now(),
    data: { url: payload.url || "", meetingId: payload.meetingId || "" },
    actions: payload.url
      ? [
          { action: "join", title: "Join Meeting" },
          { action: "open", title: "Open App" }
        ]
      : [{ action: "open", title: "Open App" }]
  };

  event.waitUntil(
    Promise.all([
      self.registration.showNotification(payload.title, options),
      // Ask any open MeetTime window to play the user's selected notify tone
      clients.matchAll({ type: "window", includeUncontrolled: true }).then((windowClients) => {
        for (const client of windowClients) {
          client.postMessage({ type: "PLAY_ALERT_TONE", payload });
        }
      })
    ])
  );
});

self.addEventListener("notificationclick", (event) => {
  const action = event.action;
  const meetUrl = event.notification?.data?.url || "";
  event.notification.close();

  if (action === "join" && meetUrl) {
    event.waitUntil(clients.openWindow(meetUrl));
    return;
  }

  event.waitUntil(
    clients.matchAll({ type: "window", includeUncontrolled: true }).then((windowClients) => {
      for (const client of windowClients) {
        if ("focus" in client) {
          return client.focus();
        }
      }
      if (action !== "open" && meetUrl) {
        return clients.openWindow(meetUrl);
      }
      return clients.openWindow("./#app");
    })
  );
});
