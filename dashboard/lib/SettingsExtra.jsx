"use client";

import { useEffect, useState } from "react";
import { BellRing, CalendarDays, Download, PhoneCall, Star, Store, Upload, UserPlus } from "lucide-react";
import { API, api, getToken, setToken } from "./api";
import { enablePush } from "./push";
import { useToast } from "./ui";

export function FollowupsTab({ b, setB, setS, s, save }) {
  return (
    <div className="card" style={{ maxWidth: 680 }}>
      <h2 className="row" style={{ gap: 8 }}><Star size={18} color="var(--brand)" />Google reviews</h2>
      <p className="small muted">After each visit Riya asks how it went. Customers who rate it 4 or 5 get this link to leave a Google review;
        anyone unhappy comes to you on WhatsApp first.</p>
      <label>Your Google review link (from Google Business Profile → "Ask for reviews")
        <input value={b.google_review_url || ""} onChange={setB("google_review_url")} placeholder="https://g.page/r/..." /></label>
      <h2 className="row" style={{ gap: 8, marginTop: 22 }}><PhoneCall size={18} color="var(--brand)" />Reminder calls</h2>
      <label className="check"><input type="checkbox" checked={!!b.reminder_calls}
        onChange={(e) => setS({ ...s, business: { ...b, reminder_calls: e.target.checked } })} />
        Riya calls customers between 5 and 8 pm the evening before their appointment</label>
      <p className="small muted">"Kal 6:30 ka appointment hai, aa rahe hain na?" If they can't come, she moves or cancels it. Needs your Alaap phone number
        (Settings → Channels). WhatsApp reminders 2 hours before still go out either way.</p>
      <button className="btn" onClick={() => save("/api/settings/business", { google_review_url: b.google_review_url || "", reminder_calls: !!b.reminder_calls })}>Save</button>
    </div>
  );
}

export function TeamTab() {
  const toast = useToast();
  const [team, setTeam] = useState(null);
  const [f, setF] = useState({ name: "", email: "" });
  const [made, setMade] = useState(null);
  const [branch, setBranch] = useState({ name: "", city: "" });
  const load = () => api("/api/team").then(setTeam).catch((e) => toast(e.message, "bad"));
  useEffect(() => { load(); }, []); // eslint-disable-line
  const add = async () => {
    try { setMade(await api("/api/team", { method: "POST", body: f })); setF({ name: "", email: "" }); load(); }
    catch (e) { toast(e.message, "bad"); }
  };
  const addBranch = async () => {
    if (!confirm(`Add "${branch.name}" as a new branch? It starts with sample prices you can edit.`)) return;
    try { const r = await api("/api/branches", { method: "POST", body: branch }); setToken(r.token); window.location.href = "/setup"; }
    catch (e) { toast(e.message, "bad"); }
  };
  return (
    <div className="stack" style={{ maxWidth: 680 }}>
      <div className="card">
        <h2 className="row" style={{ gap: 8 }}><UserPlus size={18} color="var(--brand)" />Staff logins</h2>
        <p className="small muted">Staff can see bookings, orders, callbacks and conversations, and chat with Riya. Only you can change prices,
          settings, billing and offers.</p>
        {team && <table className="inner" style={{ marginBottom: 14 }}><tbody>{team.map((u) => (
          <tr key={u.id}><td><b>{u.name || u.email}</b><div className="small muted">{u.email}</div></td>
            <td><span className={"pill " + (u.role === "owner" ? "" : "grey")}>{u.role}{u.you ? " (you)" : ""}</span></td>
            <td style={{ textAlign: "right" }}>{u.role === "staff" && <button className="btn danger small" onClick={() =>
              confirm(`Remove ${u.email}? They're signed out right away.`) && api(`/api/team/${u.id}`, { method: "DELETE" }).then(load)}>Remove</button>}</td></tr>))}
        </tbody></table>}
        <div className="grid-2" style={{ gap: 10 }}>
          <label>Name<input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></label>
          <label>Email<input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></label>
        </div>
        <button className="btn" disabled={!f.email} onClick={add}>Add staff login</button>
        {made && <div className="callout good" style={{ marginTop: 12 }}><div>Login created for <b>{made.email}</b>. Password (shown once): <code>{made.password}</code>.
          Share it with them privately; they can change it in Settings → Account.</div></div>}
      </div>
      <div className="card">
        <h2 className="row" style={{ gap: 8 }}><Store size={18} color="var(--brand)" />Another branch</h2>
        <p className="small muted">Run a second shop from the same login. Switch between them at the top of the menu.</p>
        <div className="grid-2" style={{ gap: 10 }}>
          <label>Branch name<input value={branch.name} onChange={(e) => setBranch({ ...branch, name: e.target.value })} placeholder="Glow Salon, Rajpura" /></label>
          <label>City<input value={branch.city} onChange={(e) => setBranch({ ...branch, city: e.target.value })} /></label>
        </div>
        <button className="btn ghost" disabled={branch.name.trim().length < 3} onClick={addBranch}>Add branch</button>
      </div>
    </div>
  );
}

export function ConnectionsTab() {
  const toast = useToast();
  const [cal, setCal] = useState(null);
  useEffect(() => { api("/api/calendar").then((r) => setCal(r.url)).catch(() => {}); }, []);
  return (
    <div className="stack" style={{ maxWidth: 680 }}>
      <div className="card">
        <h2 className="row" style={{ gap: 8 }}><CalendarDays size={18} color="var(--brand)" />Google Calendar</h2>
        <p className="small muted">See every booking in Google Calendar on your phone. In Google Calendar (on a computer): Other calendars → + → From URL,
          then paste this link. Google refreshes it every few hours.</p>
        {cal ? <div className="row" style={{ flexWrap: "nowrap" }}><input readOnly value={cal} />
          <button className="btn ghost small" onClick={() => navigator.clipboard.writeText(cal).then(() => toast("Copied"))}>Copy</button></div> : null}
        <button className="btn ghost small" style={{ marginTop: 10 }} onClick={() => api("/api/calendar/token", { method: "POST" })
          .then((r) => { setCal(r.url); toast(cal ? "New link made; the old one stops working" : "Calendar link ready"); })}>
          {cal ? "Make a new link" : "Create calendar link"}</button>
      </div>
      <div className="card">
        <h2 className="row" style={{ gap: 8 }}><BellRing size={18} color="var(--brand)" />Notifications on this phone</h2>
        <p className="small muted">Get bookings, orders, complaints and Riya's questions as phone notifications. Tip: open this dashboard on your
          phone and choose "Add to Home Screen" to use Alaap like an app.</p>
        <button className="btn" onClick={() => enablePush().then(() => toast("Notifications on: a test one is on its way")).catch((e) => toast(e.message, "bad"))}>
          Turn on notifications</button>
      </div>
    </div>
  );
}

async function download(path, name) {
  const r = await fetch(API + path, { headers: { Authorization: `Bearer ${getToken()}` } });
  if (!r.ok) throw new Error("Download failed");
  const url = URL.createObjectURL(await r.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click(); URL.revokeObjectURL(url);
}

export function DataTab() {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const upload = async (file) => {
    setBusy(true);
    try {
      const fd = new FormData(); fd.append("file", file);
      const r = await fetch(API + "/api/import/products", { method: "POST", body: fd, headers: { Authorization: `Bearer ${getToken()}` } });
      const d = await r.json();
      if (!r.ok) throw new Error(d.detail || "Import failed");
      toast(`${d.added} added, ${d.updated} updated${d.skipped ? `, ${d.skipped} rows skipped` : ""}`);
    } catch (e) { toast(e.message, "bad"); }
    setBusy(false);
  };
  return (
    <div className="stack" style={{ maxWidth: 680 }}>
      <div className="card">
        <h2 className="row" style={{ gap: 8 }}><Upload size={18} color="var(--brand)" />Import items and stock (CSV)</h2>
        <p className="small muted">From your billing software, POS or a spreadsheet. Columns: <code>name</code>, <code>price</code>, and optionally
          <code>unit</code>, <code>stock</code>, <code>aliases</code>. Items with the same name are updated.</p>
        <label className="btn ghost" style={{ display: "inline-flex", color: "var(--brand-ink)" }}>{busy ? "Importing…" : "Choose CSV file"}
          <input type="file" accept=".csv,text/csv" hidden onChange={(e) => e.target.files[0] && upload(e.target.files[0])} /></label>
      </div>
      <div className="card">
        <h2 className="row" style={{ gap: 8 }}><Download size={18} color="var(--brand)" />Export</h2>
        <p className="small muted">Orders open in Excel and can be entered into Tally; items can be edited and imported back.</p>
        <div className="row">
          <button className="btn ghost" onClick={() => download("/api/export/orders.csv?days=31", "alaap-orders.csv").catch((e) => toast(e.message, "bad"))}>Orders (last 31 days)</button>
          <button className="btn ghost" onClick={() => download("/api/export/products.csv", "alaap-items.csv").catch((e) => toast(e.message, "bad"))}>Items & prices</button>
        </div>
      </div>
    </div>
  );
}
