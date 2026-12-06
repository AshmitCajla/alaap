"use client";

import { useEffect, useRef, useState } from "react";
import { Play, Power, Receipt, Volume2 } from "lucide-react";
import { API, api, getToken } from "../../../lib/api";
import { useMe } from "../../../lib/Shell";
import { PageHead, useToast, when } from "../../../lib/ui";

const POLL_MS = 3000;
const LABEL = { booking: "New booking", booking_change: "Booking changed", booking_cancel: "Booking cancelled", order: "New order",
  paid: "Payment", missed_call: "Missed call", alert: "Needs you", summary: "Today so far", test: "Test" };

export default function Soundbox() {
  const me = useMe();
  const toast = useToast();
  const [on, setOn] = useState(false);
  const [now, setNow] = useState(null); // the announcement on the display
  const [recent, setRecent] = useState([]);
  const [level, setLevel] = useState(0);
  const [offline, setOffline] = useState(false);
  const ctx = useRef(null), last = useRef(null), queue = useRef([]), busy = useRef(false), wake = useRef(null), alive = useRef(false);

  // the light bar follows the voice
  const analyser = useRef(null);
  useEffect(() => {
    let raf;
    const tick = () => {
      const a = analyser.current;
      if (a) {
        const buf = new Uint8Array(a.fftSize);
        a.getByteTimeDomainData(buf);
        let sum = 0; for (const v of buf) sum += ((v - 128) / 128) ** 2;
        setLevel(Math.min(1, Math.sqrt(sum / buf.length) * 5));
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, []);

  const chime = (ac) => {
    [[1318.5, 0], [1760, 0.14]].forEach(([f, dt]) => { // E6 then A6
      const o = ac.createOscillator(), g = ac.createGain(), t = ac.currentTime + dt;
      o.frequency.value = f; o.type = "sine";
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.25, t + 0.01); g.gain.exponentialRampToValueAtTime(0.001, t + 0.55);
      o.connect(g).connect(ac.destination); o.start(t); o.stop(t + 0.6);
    });
    return new Promise((r) => setTimeout(r, 450));
  };

  const speak = async (item) => {
    const ac = ctx.current;
    setNow(item);
    setRecent((r) => [item, ...r.filter((x) => x.id !== item.id)].slice(0, 12));
    await chime(ac);
    try {
      const res = await fetch(`${API}/api/soundbox/${item.id}/audio`, { headers: { Authorization: `Bearer ${getToken()}` } });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "No voice");
      const buf = await ac.decodeAudioData(await res.arrayBuffer());
      const src = ac.createBufferSource(), an = ac.createAnalyser();
      an.fftSize = 512; src.buffer = buf; src.connect(an).connect(ac.destination);
      analyser.current = an;
      await new Promise((r) => { src.onended = r; src.start(); });
    } catch (e) {
      toast(e.message, "bad");
    }
    analyser.current = null; setLevel(0);
  };

  const drain = async () => {
    if (busy.current) return;
    busy.current = true;
    while (queue.current.length && alive.current) await speak(queue.current.shift());
    busy.current = false;
  };

  const poll = async () => {
    try {
      const opening = last.current === null;
      const r = await api(opening ? "/api/soundbox/feed" : `/api/soundbox/feed?after=${last.current}`);
      setOffline(false);
      if (opening) setRecent(r.recent);
      last.current = r.last;
      if (r.items.length) { queue.current.push(...r.items); drain(); }
    } catch { setOffline(true); }
  };

  useEffect(() => {
    if (!on) return;
    alive.current = true;
    poll();
    const id = setInterval(poll, POLL_MS);
    return () => { alive.current = false; clearInterval(id); };
  }, [on]); // eslint-disable-line react-hooks/exhaustive-deps

  const start = async () => {
    ctx.current = ctx.current || new (window.AudioContext || window.webkitAudioContext)();
    await ctx.current.resume();
    try { wake.current = await navigator.wakeLock?.request("screen"); } catch {}
    setOn(true);
  };
  const stop = () => { setOn(false); queue.current = []; try { wake.current?.release(); } catch {} };
  const ask = async (path) => {
    try { const item = await api(path, { method: "POST" }); last.current = Math.max(last.current ?? 0, item.id); queue.current.push(item); drain(); }
    catch (e) { toast(e.message, "bad"); }
  };
  const replay = (item) => { if (on) { queue.current.push(item); drain(); } };

  const shown = now || recent[0];
  return (
    <>
      <PageHead title="Soundbox" sub={`Keep this page open on a phone or tablet by your counter. ${me.business.assistant_name || "Your assistant"} says new bookings, orders and payments out loud, so you never have to look.`} />
      <div className="sbx-wrap">
        <div className={`sbx ${on ? "on" : ""}`}>
          <div className="sbx-grille" />
          <div className="sbx-light" style={{ opacity: on ? 0.35 + level * 0.65 : 0.15, boxShadow: on ? `0 0 ${8 + level * 36}px rgba(94,234,212,${0.25 + level * 0.6})` : "none" }} />
          <div className="sbx-lcd">
            {!on ? <span className="sbx-dim">OFF</span> : shown ? (
              <><div className="sbx-kind">{LABEL[shown.kind] || "Alaap"}</div><div className="sbx-text">{shown.text}</div></>
            ) : <span className="sbx-dim">Listening for bookings…</span>}
          </div>
          <div className="sbx-btns">
            {!on ? <button className="btn" onClick={start}><Power size={18} />Start soundbox</button> : (<>
              <button className="btn secondary" onClick={() => ask("/api/soundbox/summary")}><Receipt size={16} />Aaj ka hisaab</button>
              <button className="btn secondary" onClick={() => ask("/api/soundbox/test")}><Volume2 size={16} />Test</button>
              <button className="btn ghost" onClick={stop}>Stop</button></>)}
          </div>
          {on && offline && <div className="sbx-off">Can't reach Alaap. Retrying…</div>}
        </div>
        <div className="card pad-0">
          <div className="card-head"><h2>Said recently</h2></div>
          {!recent.length ? <div className="muted small" style={{ padding: 16 }}>Nothing yet. New bookings, orders, payments and urgent complaints show up here.</div> : (
            <div className="list">{recent.map((x) => (
              <div key={x.id} className="list-row" style={{ alignItems: "flex-start" }}>
                <div style={{ flex: 1 }}><div className="small muted">{LABEL[x.kind] || x.kind} · {when(x.created)}</div>{x.text}</div>
                {on && <button className="btn ghost small" onClick={() => replay(x)} aria-label="Say again"><Play size={14} /></button>}
              </div>))}</div>)}
        </div>
      </div>
      <style jsx>{`
        .sbx-wrap { display: grid; grid-template-columns: minmax(300px, 440px) 1fr; gap: 20px; align-items: start; }
        @media (max-width: 860px) { .sbx-wrap { grid-template-columns: 1fr; } }
        .sbx { position: relative; border-radius: 40px; padding: 30px 28px 26px; color: #e7efed;
          background: linear-gradient(160deg, #2b383d 0%, #172124 60%, #0f1719 100%);
          box-shadow: 0 30px 60px rgba(15, 23, 25, .3), inset 0 2px 0 rgba(255, 255, 255, .08); }
        .sbx-grille { height: 110px; border-radius: 22px; background-color: #202b2f;
          background-image: radial-gradient(circle, #0a0f10 4px, transparent 5px); background-size: 20px 20px; }
        .sbx-light { height: 10px; border-radius: 6px; margin: 18px 0; background: #5eead4; transition: opacity .08s; }
        .sbx-lcd { min-height: 150px; border-radius: 16px; background: #0b1f1a; border: 2px solid #22312f; padding: 16px 18px;
          display: flex; flex-direction: column; justify-content: center; color: #5eead4; text-shadow: 0 0 10px rgba(94, 234, 212, .45); }
        .sbx-kind { font: 700 13px/1.2 ui-monospace, Menlo, monospace; letter-spacing: .12em; text-transform: uppercase; opacity: .8; margin-bottom: 8px; }
        .sbx-text { font-size: 20px; line-height: 1.45; font-weight: 600; }
        .sbx-dim { font: 700 18px ui-monospace, Menlo, monospace; letter-spacing: .1em; opacity: .5; text-align: center; }
        .sbx-btns { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; margin-top: 20px; }
        .sbx-off { margin-top: 12px; text-align: center; font-size: 13px; color: #f3bf5a; }
      `}</style>
    </>
  );
}
