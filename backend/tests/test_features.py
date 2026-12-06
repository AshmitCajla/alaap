"""The second wave of features: learning loop, mood alerts, feedback + reviews, live transfer, missed-call rescue,
reminder calls, offers with opt-out, monthly report, password reset, team, branches, calendar, CSV, push, languages."""

import io
import re
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from alaap import config, db, jobs, models, seed, timeutil
from alaap.api import main
from alaap.channels import whatsapp
from alaap.engine import Engine, greeting
from alaap.skills import owner as owner_skill
from alaap.skills import support
from alaap.skills.base import Context
from alaap.state import MemoryStore

NOW = datetime(2026, 11, 10, 12, 0)  # a Tuesday, noon: Glow is open


@pytest.fixture
def client(tmp_path, monkeypatch):
    db.configure(f"sqlite:///{tmp_path / 'f.db'}")
    timeutil.freeze(NOW)
    seed.seed()
    monkeypatch.setattr(main.config, "RUN_JOBS", False)
    monkeypatch.setattr(config, "RATE_LOGIN_PER_MIN", 1000)  # the clock is frozen, so every login is "this minute"
    with TestClient(main.app) as c:
        yield c
    timeutil.freeze(None)


def login(c, email="owner@glow.demo", password="demo1234"):
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


def glow(s):
    return s.scalar(select(models.Business).where(models.Business.slug == "glow-salon"))


def ctx_for(s, channel="phone", phone="9876511111", verified=True):
    biz = glow(s)
    conv = models.Conversation(business_id=biz.id, channel=channel, caller_phone=phone, phone_verified=verified)
    s.add(conv)
    s.flush()
    return Context(business_id=biz.id, conversation_id=conv.id, channel=channel, caller_phone=phone,
                   phone_verified=verified)


def alerts(s, contains=""):
    return [o.body for o in s.scalars(select(models.Outbox).where(models.Outbox.kind == "owner_alert"))
            if contains in o.body]


def test_learning_loop(client):
    with db.session() as s:
        ctx = ctx_for(s)
        support.note_unknown_question(ctx, s, "How much is the bridal makeup package?")
        support.note_unknown_question(ctx, s, "how much is the bridal makeup package")  # same question again
        q = s.scalar(select(models.Question))
        assert q.asked == 2 and q.status == "open"
        assert len(alerts(s, f"(Q{q.id})")) == 1  # the owner is asked once
        qid = q.id
        owner_ctx = Context(business_id=ctx.business_id, conversation_id=ctx.conversation_id, is_owner=True)
        assert {"id": qid, "question": q.text, "times_asked": 2} in owner_skill.list_open_questions(owner_ctx, s)["questions"]
        owner_skill.answer_question(owner_ctx, s, qid, "Bridal makeup starts at Rs 15,000")
    with db.session() as s:
        assert s.get(models.Question, qid).status == "answered"
        assert s.scalar(select(models.Faq.answer).where(models.Faq.question.contains("bridal"))) == \
            "Bridal makeup starts at Rs 15,000"
    # the dashboard can answer too
    with db.session() as s:
        support.note_unknown_question(ctx_for(s), s, "Do you do keratin treatment?")
    h = login(client)
    open_qs = client.get("/api/questions", headers=h).json()
    assert [x["text"] for x in open_qs] == ["Do you do keratin treatment?"]
    assert client.post(f"/api/questions/{open_qs[0]['id']}/answer", json={"answer": "Yes, Rs 3000"}, headers=h).is_success
    assert client.get("/api/questions", headers=h).json() == []


class Say:
    def __init__(self, *texts):
        self.texts = list(texts)

    def chat(self, messages, tools=None, temperature=None, on_text=None):
        return {"role": "assistant", "content": self.texts.pop(0)}


def test_upset_customer_alerts_owner_once(client):
    e = Engine(llm=Say("Maaf kijiye ji.", "Ji, main samajh sakti hoon."), state=MemoryStore())
    cid = e.start(1, "phone", "9876512345", verified=True).conversation_id
    e.reply(cid, "Bilkul bekaar service thi, mujhe refund chahiye!")
    e.reply(cid, "Ye fraud hai")
    with db.session() as s:
        assert s.get(models.Conversation, cid).mood == "upset"
        assert len(alerts(s, "Upset customer")) == 1


def test_feedback_review_link_and_low_rating(client):
    with db.session() as s:
        glow(s).google_review_url = "https://g.page/r/glow-review"
        ctx = ctx_for(s)
        happy = support.record_feedback(ctx, s, 5, "Great haircut")
        assert happy["review_link"] == "https://g.page/r/glow-review"
        again = support.record_feedback(ctx, s, 5)
        assert "review_link" not in again  # not pestered twice
        support.record_feedback(ctx_for(s, phone="9876522222"), s, 2, "Waited 40 minutes")
        assert alerts(s, "Feedback 2/5")
    h = login(client)
    assert client.get("/api/feedback", headers=h).json()["count"] == 3


def test_transfer_to_owner(client):
    with db.session() as s:
        with pytest.raises(Exception, match="phone calls"):
            support.transfer_to_owner(ctx_for(s, channel="web"), s, "wants a human")
        ctx = ctx_for(s)
        r = support.transfer_to_owner(ctx, s, "wants to talk to the owner")
        assert r["done"] == "transferring" and ctx.handoff
        assert s.scalar(select(models.Ticket.issue)).startswith("Transferred to the owner")
    timeutil.freeze(datetime(2026, 11, 10, 23, 0))  # after closing
    with db.session() as s:
        with pytest.raises(Exception, match="closed"):
            support.transfer_to_owner(ctx_for(s), s, "late caller")


def test_missed_call_rescue(client, monkeypatch):
    e = Engine(llm=Say(), state=MemoryStore())
    cid = e.start(1, "phone", "9876533333", verified=True).conversation_id
    e.end(cid, 4)  # hung up without a word
    cid2 = e.start(1, "phone", "9876533333", verified=True).conversation_id
    e.end(cid2, 3)  # again: only one WhatsApp a day
    with db.session() as s:
        rescue = s.scalars(select(models.Outbox).where(models.Outbox.kind == "missed_call")).all()
        assert len(rescue) == 1 and rescue[0].to_phone == "9876533333" and "WhatsApp" in rescue[0].body
    # Exotel's webhook for unanswered calls needs the token
    monkeypatch.setattr(config, "EXOTEL_WS_TOKEN", "tok")
    with db.session() as s:
        glow(s).exotel_number = "8047112345"
    assert client.get("/webhooks/exotel/missed?CallFrom=09876544444&CallTo=08047112345").status_code == 403
    assert client.get("/webhooks/exotel/missed?token=tok&CallFrom=09876544444&CallTo=08047112345").is_success
    with db.session() as s:
        assert s.scalar(select(models.Outbox.id).where(models.Outbox.to_phone == "9876544444"))


def test_reminder_calls(client, monkeypatch):
    from alaap.skills import appointments as ap

    with db.session() as s:
        biz = glow(s)
        biz.reminder_calls, biz.exotel_number = True, "8047112345"
        cust = models.Customer(business_id=biz.id, name="Rohit", phone="9812345670")
        s.add(cust)
        s.flush()
        svc, staff = biz.services[0], biz.staff[0]
        tomorrow = datetime(2026, 11, 11, 18, 30)
        appt = models.Appointment(ref="7777", business_id=biz.id, customer_id=cust.id, service_id=svc.id,
                                  staff_id=staff.id, start_at=tomorrow, end_at=tomorrow + timedelta(minutes=30))
        s.add(appt)
        s.flush()
        appt_id = appt.id
    assert jobs.reminder_calls() == 0  # noon: too early
    timeutil.freeze(datetime(2026, 11, 10, 18, 0))
    assert jobs.reminder_calls() == 1
    assert jobs.reminder_calls() == 0  # not twice
    jobs.send_outbox()
    with db.session() as s:
        call = s.scalar(select(models.Outbox).where(models.Outbox.kind == "reminder_call"))
        assert call.channel == "call" and call.status == "logged" and "EXOTEL_FLOW_ID" in call.error
    # when the call connects, Riya opens with the reminder
    hello = Engine(llm=Say(), state=MemoryStore()).start(1, "phone", "9812345670", verified=True,
                                                         purpose={"kind": "reminder", "appointment_id": appt_id})
    assert "Rohit ji" in hello.text and "18:30" in hello.text and "aa rahe hain" in hello.text


def test_offers_opt_out_and_template_gate(client, monkeypatch):
    with db.session() as s:
        biz = glow(s)
        for i in range(3):
            s.add(models.Customer(business_id=biz.id, name=f"C{i}", phone=f"98000000{i:02d}"))
    assert whatsapp.opt_in_out(glow_obj(), "9800000001", "stop") is not None  # replied STOP
    h = login(client)
    info = client.get("/api/offers", headers=h).json()
    assert info["audiences"]["all"] == 2 and info["opted_out"] == 1 and info["template_ready"] is False
    r = client.post("/api/offers", json={"text": "Diwali special: facial at Rs 699 this week!", "audience": "all"},
                    headers=h)
    assert r.json()["queued"] == 2
    assert client.post("/api/offers", json={"text": "Another offer today please", "audience": "all"},
                       headers=h).status_code == 429
    jobs.send_outbox()
    with db.session() as s:
        offers = s.scalars(select(models.Outbox).where(models.Outbox.kind == "offer")).all()
        assert {o.to_phone for o in offers} == {"9800000000", "9800000002"}
        assert all(o.status == "logged" and "marketing template" in o.error for o in offers)
        assert all("Reply STOP" in o.body for o in offers)
    assert "phir se" in whatsapp.opt_in_out(glow_obj(), "9800000001", "START")


def glow_obj():
    with db.session() as s:
        b = glow(s)
        s.expunge(b)
        return b


def test_monthly_report(client):
    from alaap import metrics

    seed.demo_activity()
    with db.session() as s:
        r = metrics.monthly(s, glow(s), 2026, 11)
        assert r["conversations"] >= 1 and r["bookings"] >= 1 and "November with Alaap" in r["text"]
    timeutil.freeze(datetime(2026, 12, 1, 11, 0))
    assert jobs.monthly_reports() >= 1
    assert jobs.monthly_reports() == 0  # once a month
    h = login(client)
    assert client.get("/api/report/monthly?month=2026-11", headers=h).json()["month"] == "2026-11"


def test_password_reset_by_whatsapp_code(client):
    r = client.post("/api/auth/reset/request", json={"email": "owner@glow.demo"}).json()
    assert r["hint"].startswith("WhatsApp ending")
    assert "hint" not in client.post("/api/auth/reset/request", json={"email": "nobody@x.com"}).json()
    with db.session() as s:
        body = s.scalar(select(models.Outbox.body).where(models.Outbox.kind == "otp"))
    code = re.search(r"\b(\d{6})\b", body).group(1)
    bad = "000000" if code != "000000" else "111111"
    assert client.post("/api/auth/reset/confirm", json={"email": "owner@glow.demo", "code": bad,
                                                         "password": "newpassword1"}).status_code == 400
    ok = client.post("/api/auth/reset/confirm", json={"email": "owner@glow.demo", "code": code,
                                                       "password": "newpassword1"})
    assert ok.status_code == 200
    login(client, password="newpassword1")
    assert client.post("/api/auth/reset/confirm", json={"email": "owner@glow.demo", "code": code,
                                                         "password": "again12345"}).status_code == 400  # used once


def test_team_logins_and_roles(client):
    h = login(client)
    r = client.post("/api/team", json={"name": "Gurpreet", "email": "gurpreet@glow.demo"}, headers=h).json()
    staff = login(client, r["email"], r["password"])
    assert client.get("/api/appointments", headers=staff).status_code == 200
    assert client.get("/api/me", headers=staff).json()["user"]["role"] == "staff"
    assert client.put("/api/settings/business", json={"name": "Hacked"}, headers=staff).status_code == 403
    assert client.post("/api/billing/checkout", json={"plan": "pro"}, headers=staff).status_code == 403
    assert client.get("/api/team", headers=staff).status_code == 403
    uid = next(u["id"] for u in client.get("/api/team", headers=h).json() if u["role"] == "staff")
    assert client.delete(f"/api/team/{uid}", headers=h).is_success
    assert client.get("/api/me", headers=staff).status_code == 401


def test_branches(client):
    h = login(client)
    r = client.post("/api/branches", json={"name": "Glow Salon Rajpura", "city": "Rajpura"}, headers=h).json()
    me = client.get("/api/me", headers=h).json()
    assert {b["name"] for b in me["branches"]} == {"Glow Unisex Salon", "Glow Salon Rajpura"}
    other = {"Authorization": "Bearer " + client.post("/api/auth/switch", json={"business_id": r["id"]},
                                                      headers=h).json()["token"]}
    assert client.get("/api/me", headers=other).json()["business"]["name"] == "Glow Salon Rajpura"
    kirana = login(client, "owner@kirana.demo")
    assert client.post("/api/auth/switch", json={"business_id": r["id"]}, headers=kirana).status_code == 403


def test_calendar_feed(client):
    seed.demo_activity()
    h = login(client)
    url = client.post("/api/calendar/token", headers=h).json()["url"]
    ics = client.get(url.replace(config.PUBLIC_URL, "")).text
    assert ics.startswith("BEGIN:VCALENDAR") and "BEGIN:VEVENT" in ics and "Haircut" in ics
    assert client.get("/cal/not-a-token.ics").status_code == 404


def test_csv_import_export(client):
    h = login(client, "owner@kirana.demo")
    data = "Name,Price,Unit,Stock\nAashirvaad Atta,299,5 kg,40\nMaggi,14,1 pc,200\n,10,,\nBad price,abc,,\n"
    r = client.post("/api/import/products", files={"file": ("stock.csv", data, "text/csv")}, headers=h).json()
    assert r == {"added": 1, "updated": 1, "skipped": 2}
    rows = client.get("/api/export/products.csv", headers=h).text.splitlines()
    assert rows[0] == "name,price_inr,unit,stock,aliases,active" and any(x.startswith("Maggi,14") for x in rows)
    assert client.get("/api/export/orders.csv", headers=h).text.startswith("date,order_ref")


def test_push_keys_and_subscribe_gate(client):
    from alaap import push

    pub, priv = push.generate_keys()
    assert len(pub) == 87 and len(priv) == 43  # 65-byte public point, 32-byte private key, base64url
    h = login(client)
    assert client.get("/api/push/key", headers=h).json()["key"] is None
    assert client.post("/api/push/subscribe", json={"endpoint": "https://x", "keys": {}}, headers=h).status_code == 503


def test_greetings_in_more_languages(client):
    with db.session() as s:
        biz = glow(s)
        biz.languages = "Tamil, English"
        assert greeting(biz, "phone").startswith("வணக்கம்!") and "Glow Unisex Salon" in greeting(biz, "phone")
        biz.languages = "English"
        assert greeting(biz, "web") == "Hello! I'm Riya from Glow Unisex Salon. How can I help?"
        biz.languages = "Punjabi, Hindi"
        assert greeting(biz, "phone").startswith("Sat Sri Akal")


def test_soundbox_announcements(client, monkeypatch):
    from alaap import speech
    from alaap.skills import appointments as ap
    from alaap.spoken import for_speech

    h = login(client)
    first = client.get("/api/soundbox/feed", headers=h).json()
    assert first["items"] == []  # opening the page never replays old announcements
    after = first["last"]

    with db.session() as s:
        c = ctx_for(s)
        c.user_turn = 1
        svc = s.scalar(select(models.Service).where(models.Service.business_id == c.business_id,
                                                    models.Service.name.like("Haircut%")))
        p = ap.prepare_booking(c, s, customer_name="Rohit Kumar", service_id=svc.id, start="2026-11-11 18:30")
        ap.do_book(c, s, c.pending[p["action_id"]])
        support.log_complaint(c, s, "Haircut was uneven", name="Aman")

    feed = client.get(f"/api/soundbox/feed?after={after}", headers=h).json()
    kinds = [x["kind"] for x in feed["items"]]
    assert kinds == ["booking", "alert"], kinds
    booking = feed["items"][0]
    assert booking["text"].startswith("Nayi booking aayi hai! Rohit, kal shaam 6:30 baje, Haircut")
    assert "saade chhe baje" in for_speech(booking["text"])  # said like a person, as on calls
    assert "Aman" in feed["items"][1]["text"]
    assert client.get(f"/api/soundbox/feed?after={feed['last']}", headers=h).json()["items"] == []

    # Today's summary counts the booking
    summ = client.post("/api/soundbox/summary", headers=h).json()
    assert summ["kind"] == "summary" and "1 booking" in summ["text"]

    # Audio comes from Gnani in the shop's voice, with numbers rewritten for speech; cached per announcement
    said = []

    class FakeGnani:
        def synthesize(self, text, **kw):
            said.append((text, kw.get("voice")))
            return b"RIFF-fake-wav"
    monkeypatch.setattr(speech, "provider", lambda: FakeGnani())
    r = client.get(f"/api/soundbox/{booking['id']}/audio", headers=h)
    assert r.status_code == 200 and r.content == b"RIFF-fake-wav" and r.headers["content-type"] == "audio/wav"
    client.get(f"/api/soundbox/{booking['id']}/audio", headers=h)
    assert len(said) == 1 and "saade chhe baje" in said[0][0]

    # Another shop can't hear this shop's announcements
    other = login(client, "owner@kirana.demo")
    assert client.get(f"/api/soundbox/{booking['id']}/audio", headers=other).status_code == 404
    assert all(x["id"] != booking["id"] for x in client.get("/api/soundbox/feed", headers=other).json()["recent"])
    assert client.get("/api/soundbox/feed?after=0", headers=other).json()["items"] == []
    assert client.get("/api/soundbox/feed").status_code == 401


def test_soundbox_payment_and_missed_call(client):
    from alaap.api import public
    from alaap.spoken import for_speech

    with db.session() as s:
        kirana = s.scalar(select(models.Business).where(models.Business.slug == "sharma-kirana"))
        cust = models.Customer(business_id=kirana.id, phone="9876533335", name="Meena")
        s.add(cust)
        s.flush()
        o = models.Order(ref="4120", business_id=kirana.id, customer_id=cust.id, address="12 Model Town", pincode="147001",
                         slot_date=NOW.date(), slot_label="5-7 pm", subtotal_inr=430, delivery_fee_inr=20, total_inr=450,
                         payment_method="upi", payment_status="pending", payment_link_id="plink_test_1", channel="whatsapp")
        s.add(o)
        s.flush()
        ref, total, biz_id = o.ref, o.total_inr, o.business_id
    assert public.mark_paid("plink_test_1") == ref
    assert public.mark_paid("plink_test_1") == ref  # Razorpay retries: said once
    e = Engine(llm=Say(), state=MemoryStore())
    e.end(e.start(1, "phone", "9876533334", verified=True).conversation_id, 3)
    with db.session() as s:
        paid = s.scalars(select(models.Announcement).where(models.Announcement.kind == "paid")).all()
        assert len(paid) == 1 and paid[0].business_id == biz_id
        assert paid[0].text == f"Order {ref} ka payment aa gaya hai: Rs {total} prapt hue."
        assert "chaar sau pachaas rupaye prapt hue" in for_speech(paid[0].text)
        missed = s.scalar(select(models.Announcement).where(models.Announcement.kind == "missed_call"))
        assert missed and "WhatsApp" in missed.text and missed.business_id == 1


def test_soundbox_lines_are_spoken_in_hindi():
    """Every announcement must read as Hindi to for_speech, or Gnani says the numbers in English."""
    from alaap.spoken import for_speech, is_hindi

    lines = ["Nayi booking aayi hai! Rohit, kal shaam 6:30 baje, Haircut.",
             "Nayi booking aayi hai! Rohit, 14 November dopahar 2:00 baje, Haircut.",
             "Booking badal gayi hai: Rohit, ab aaj subah 11:00 baje, Facial.",
             "Booking cancel ho gayi hai: Rohit, 14 November dopahar 2:00 baje, Haircut.",
             "Naya order 4120 aaya hai! 3 saamaan, Rs 450 ka, UPI se payment aayega.",
             "Naya order 4120 aaya hai! 3 saamaan, Rs 450 ka, cash on delivery.",
             "Order 4120 ka payment aa gaya hai: Rs 450 prapt hue.",
             "Ek missed call aayi thi, par Riya ne unhe WhatsApp bhej diya hai.",
             "Dhyaan dijiye! Aman ki shikayat aayi hai. Phone par dekh lijiye.",
             "Aaj ab tak 3 customers se baat hui, 1 booking, 0 orders, aur UPI se Rs 450 aaye."]
    for line in lines:
        assert is_hindi(line), line
        assert not re.search(r"\b(hundred|thousand|rupees|one|two|three|four|five|six)\b", for_speech(line)), for_speech(line)
