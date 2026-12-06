"use client";

import { api } from "./api";

// Installable owner app: register the service worker and subscribe this phone to push notifications.
export async function registerSW() {
  if (typeof navigator === "undefined" || !("serviceWorker" in navigator)) return null;
  try { return await navigator.serviceWorker.register("/sw.js"); } catch { return null; }
}

const b64ToBytes = (s) => {
  const pad = "=".repeat((4 - (s.length % 4)) % 4), raw = atob((s + pad).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from(raw, (c) => c.charCodeAt(0));
};

export async function enablePush() {
  if (!("Notification" in window) || !("PushManager" in window)) throw new Error("This browser can't show notifications. On iPhone, add Alaap to the Home Screen first.");
  const { key } = await api("/api/push/key");
  if (!key) throw new Error("Notifications aren't set up on the server yet (VAPID keys).");
  if ((await Notification.requestPermission()) !== "granted") throw new Error("Notifications were blocked. Allow them in the browser settings.");
  const reg = (await registerSW()) || (await navigator.serviceWorker.ready);
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToBytes(key) });
  const json = sub.toJSON();
  await api("/api/push/subscribe", { method: "POST", body: { endpoint: json.endpoint, keys: json.keys } });
  await api("/api/push/test", { method: "POST" });
}
