// Alaap owner app: push notifications (new bookings, orders, complaints) and a tap that opens the dashboard.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data.json(); } catch { d = { title: "Alaap", body: e.data && e.data.text() }; }
  e.waitUntil(self.registration.showNotification(d.title || "Alaap", {
    body: d.body || "", icon: "/icon-192.png", badge: "/icon-192.png", data: { url: d.url || "/" },
  }));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: "window" }).then((ws) => {
    const w = ws.find((x) => x.url.includes(self.location.origin));
    return w ? w.focus() : self.clients.openWindow(e.notification.data.url || "/");
  }));
});
