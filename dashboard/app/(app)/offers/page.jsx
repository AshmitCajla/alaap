"use client";

import { useState } from "react";
import { Megaphone, Send } from "lucide-react";
import { api } from "../../../lib/api";
import { useData, useMe } from "../../../lib/Shell";
import { Empty, ErrorBox, PageHead, Seg, Skeleton, useToast, when } from "../../../lib/ui";

const AUD = [["all", "All customers"], ["recent", "Came in the last 60 days"], ["lapsed", "Haven't come in 60+ days"]];

export default function Offers() {
  const me = useMe();
  const toast = useToast();
  const { data, error, reload } = useData("/api/offers");
  const [text, setText] = useState("");
  const [aud, setAud] = useState("all");
  const [busy, setBusy] = useState(false);
  if (error) return <ErrorBox error={error} />;
  if (!data) return <Skeleton rows={2} height={140} />;
  const send = async () => {
    if (!confirm(`Send this to ${data.audiences[aud]} customers on WhatsApp?`)) return;
    setBusy(true);
    try { const r = await api("/api/offers", { method: "POST", body: { text, audience: aud } }); toast(`Queued for ${r.queued} customers`); setText(""); reload(); }
    catch (e) { toast(e.message, "bad"); }
    setBusy(false);
  };
  return (
    <>
      <PageHead title="Offers" sub="Festival offers and announcements to your past customers on WhatsApp. One a day at most, so they don't mute you." />
      {!data.template_ready && <div className="callout warn" style={{ marginBottom: 16 }}><Megaphone size={18} /><div>WhatsApp only allows offers through an
        approved <b>marketing</b> template. Until the Alaap team sets one up, offers are saved in Messages sent but not delivered.</div></div>}
      <div className="grid-2">
        <div className="card">
          <h2>New offer</h2>
          <label>Message<textarea rows={4} value={text} maxLength={600} onChange={(e) => setText(e.target.value)}
            placeholder={`Diwali special at ${me.business.name}: facial at Rs 699 this week! Reply here to book.`} /></label>
          <div className="small muted" style={{ marginTop: -6, marginBottom: 12 }}>Customers can reply STOP to stop offers. We add that line for you.</div>
          <label>Send to</label>
          <Seg value={aud} onChange={setAud} options={AUD.map(([v, l]) => [v, `${l} (${data.audiences[v]})`])} />
          <div className="row"><button className="btn" disabled={busy || text.trim().length < 10 || !data.audiences[aud]} onClick={send}>
            <Send size={16} />Send to {data.audiences[aud]} customers</button>
            {data.opted_out > 0 && <span className="small muted">{data.opted_out} opted out, never messaged</span>}</div>
        </div>
        <div className="card pad-0">
          <div className="card-head"><h2>Sent</h2></div>
          {!data.sent.length ? <Empty icon={Megaphone} title="No offers yet">Your first offer shows up here.</Empty> : (
            <div className="list">{data.sent.map((c) => (
              <div key={c.id} className="list-row" style={{ alignItems: "flex-start" }}>
                <div style={{ flex: 1 }}>{c.text}<div className="small muted">{c.sent_count} customers · {AUD.find(([v]) => v === c.audience)?.[1]} · {when(c.created)}</div></div>
              </div>))}</div>)}
        </div>
      </div>
    </>
  );
}
