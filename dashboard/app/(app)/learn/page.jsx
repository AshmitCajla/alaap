"use client";

import Link from "next/link";
import { useState } from "react";
import { Lightbulb, MessageSquareText, Star } from "lucide-react";
import { api } from "../../../lib/api";
import { useData } from "../../../lib/Shell";
import { Empty, ErrorBox, PageHead, Seg, Skeleton, phoneFmt, useToast, when } from "../../../lib/ui";

function QuestionCard({ q, onDone }) {
  const toast = useToast();
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const save = async () => {
    setBusy(true);
    try { await api(`/api/questions/${q.id}/answer`, { method: "POST", body: { answer } }); toast("Saved: Riya will answer this herself now"); onDone(); }
    catch (e) { toast(e.message, "bad"); }
    setBusy(false);
  };
  return (
    <div className="card">
      <div className="row between" style={{ alignItems: "flex-start" }}>
        <div style={{ flex: 1, minWidth: 220 }}>
          <div className="small muted">Asked {q.asked > 1 ? `${q.asked} times · ` : ""}{when(q.created)}</div>
          <b style={{ fontSize: 16 }}>"{q.text}"</b>
        </div>
        {q.conversation_id && <Link className="btn plain small" href={`/conversations?id=${q.conversation_id}`}><MessageSquareText size={14} />Conversation</Link>}
      </div>
      <div className="row" style={{ marginTop: 12, flexWrap: "nowrap" }}>
        <input value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder="Type the answer once, e.g. Bridal makeup starts at Rs 15,000"
          onKeyDown={(e) => e.key === "Enter" && answer.trim() && save()} />
        <button className="btn" disabled={busy || !answer.trim()} onClick={save}>Teach Riya</button>
        <button className="btn ghost small" onClick={() => api(`/api/questions/${q.id}/dismiss`, { method: "POST" }).then(onDone)}>Skip</button>
      </div>
    </div>
  );
}

export default function Learn() {
  const [tab, setTab] = useState("questions");
  const qs = useData("/api/questions");
  const fb = useData("/api/feedback");
  return (
    <>
      <PageHead title="Questions & reviews" sub="What customers asked that Riya didn't know yet, and how they rated their visits.">
        <Seg value={tab} onChange={setTab} options={[["questions", "Questions to answer"], ["feedback", "Customer feedback"]]} />
      </PageHead>
      {tab === "questions" && (qs.error ? <ErrorBox error={qs.error} /> : !qs.data ? <Skeleton rows={3} height={110} /> : !qs.data.length ? (
        <div className="card"><Empty icon={Lightbulb} title="Riya knows everything customers asked">When she can't answer something, it shows up here
          (and on your WhatsApp). Answer once and she'll know it from then on.</Empty></div>
      ) : (
        <div className="stack">
          <div className="callout info"><Lightbulb size={18} /><div>You can also answer on WhatsApp: reply to Riya's message with <b>"Q12: your answer"</b>.</div></div>
          {qs.data.map((q) => <QuestionCard key={q.id} q={q} onDone={qs.reload} />)}
        </div>
      ))}
      {tab === "feedback" && (fb.error ? <ErrorBox error={fb.error} /> : !fb.data ? <Skeleton rows={3} /> : !fb.data.count ? (
        <div className="card"><Empty icon={Star} title="No ratings yet">After each visit, customers get a WhatsApp asking them to rate it 1–5.
          Happy customers are sent your Google review link (Settings → Follow-ups); unhappy ones come to you first.</Empty></div>
      ) : (<>
        <div className="grid-4" style={{ marginBottom: 16 }}>
          <div className="card stat"><div className="label">Average rating</div><div className="value">{fb.data.average?.toFixed(1)} <span style={{ fontSize: 18 }}>/ 5</span></div>
            <div className="hint">{fb.data.count} ratings</div></div>
          <div className="card stat"><div className="label">Sent to Google reviews</div><div className="value">{fb.data.items.filter((f) => f.review_link_sent).length}</div>
            <div className="hint">happy customers asked for a review</div></div>
        </div>
        <div className="card pad-0"><div className="list">{fb.data.items.map((f) => (
          <div key={f.id} className="list-row">
            <div className="timebox" style={{ background: f.rating >= 4 ? "var(--good-soft)" : f.rating <= 2 ? "var(--bad-soft)" : "var(--warn-soft)" }}>
              <b>{f.rating}★</b><span>{f.rating >= 4 ? "happy" : f.rating <= 2 ? "unhappy" : "okay"}</span></div>
            <div style={{ flex: 1 }}>{f.comment || <span className="muted">No comment</span>}
              <div className="small muted">{phoneFmt(f.phone)} · {when(f.created)}{f.review_link_sent ? " · review link sent" : ""}</div></div>
          </div>))}</div></div>
      </>))}
    </>
  );
}
