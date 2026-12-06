"""Owner features beyond the basics: the "Riya didn't know" questions, feedback, offers, monthly report, team and
branches, password reset by WhatsApp code, calendar feed, CSV import/export, push subscriptions, voice in Ask Alaap."""

import base64
import csv
import io
import random
import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel
from sqlalchemy import func, select

from .. import auth, config, db, managed, metrics, models, notify, onboarding, push, ratelimit
from ..engine import get_engine
from ..skills.base import normalise_phone
from ..timeutil import FMT, now
from .deps import Owner, current_owner, owner_only

router = APIRouter(prefix="/api")
public_router = APIRouter()


def _biz(s, owner: Owner) -> models.Business:
    biz = s.get(models.Business, owner.business_id)
    if not biz:
        raise HTTPException(404)
    return biz


# ---------- questions Riya couldn't answer ----------

class Answer(BaseModel):
    answer: str


@router.get("/questions")
def questions(status: str = "open", owner: Owner = Depends(current_owner)):
    with db.session() as s:
        q = select(models.Question).where(models.Question.business_id == owner.business_id)
        if status != "all":
            q = q.where(models.Question.status == status)
        rows = s.scalars(q.order_by(models.Question.id.desc()).limit(200)).all()
        return [{"id": x.id, "text": x.text, "asked": x.asked, "status": x.status, "answer": x.answer,
                 "conversation_id": x.conversation_id, "created": x.created_at.strftime(FMT)} for x in rows]


@router.post("/questions/{qid}/answer")
def answer_question(qid: int, body: Answer, owner: Owner = Depends(current_owner)):
    text = " ".join(body.answer.split())
    if not text:
        raise HTTPException(400, "Write the answer.")
    with db.session() as s:
        q = s.get(models.Question, qid)
        if not q or q.business_id != owner.business_id:
            raise HTTPException(404)
        s.add(models.Faq(business_id=q.business_id, question=q.text[:200], answer=text[:1000]))
        q.status, q.answer, q.answered_at = "answered", text, now()
    return {"ok": True}


@router.post("/questions/{qid}/dismiss")
def dismiss_question(qid: int, owner: Owner = Depends(current_owner)):
    with db.session() as s:
        q = s.get(models.Question, qid)
        if not q or q.business_id != owner.business_id:
            raise HTTPException(404)
        q.status = "dismissed"
    return {"ok": True}


# ---------- feedback ----------

@router.get("/feedback")
def feedback(owner: Owner = Depends(current_owner)):
    with db.session() as s:
        rows = s.scalars(select(models.Feedback).where(models.Feedback.business_id == owner.business_id)
                         .order_by(models.Feedback.id.desc()).limit(100)).all()
        avg = s.scalar(select(func.avg(models.Feedback.rating)).where(models.Feedback.business_id == owner.business_id))
        return {"average": round(float(avg), 2) if avg else None, "count": len(rows),
                "items": [{"id": f.id, "rating": f.rating, "comment": f.comment, "phone": f.phone,
                           "review_link_sent": f.review_link_sent, "conversation_id": f.conversation_id,
                           "created": f.created_at.strftime(FMT)} for f in rows]}


# ---------- offers ----------

class Offer(BaseModel):
    text: str
    audience: str = "all"  # all | recent | lapsed


def _audience(s, biz: models.Business, audience: str):
    q = select(models.Customer).where(models.Customer.business_id == biz.id, models.Customer.opted_out.is_not(True))
    cutoff = now(biz.timezone) - timedelta(days=60)
    if audience == "recent":
        q = q.where(models.Customer.last_seen_at >= cutoff)
    elif audience == "lapsed":
        q = q.where(models.Customer.last_seen_at < cutoff)
    return s.scalars(q).all()


@router.get("/offers")
def offers(owner: Owner = Depends(current_owner)):
    with db.session() as s:
        biz = _biz(s, owner)
        sent = s.scalars(select(models.Campaign).where(models.Campaign.business_id == biz.id)
                         .order_by(models.Campaign.id.desc()).limit(30)).all()
        opted = s.scalar(select(func.count(models.Customer.id)).where(models.Customer.business_id == biz.id,
                                                                      models.Customer.opted_out.is_(True))) or 0
        return {"audiences": {a: len(_audience(s, biz, a)) for a in ("all", "recent", "lapsed")},
                "opted_out": opted, "template_ready": bool(config.WHATSAPP_MARKETING_TEMPLATE),
                "sent": [{"id": c.id, "text": c.text, "audience": c.audience, "sent_count": c.sent_count,
                          "created": c.created_at.strftime(FMT)} for c in sent]}


@router.post("/offers")
def send_offer(body: Offer, owner: Owner = Depends(owner_only)):
    text = body.text.strip()
    if not 10 <= len(text) <= 600:
        raise HTTPException(400, "Write the offer in 10 to 600 characters.")
    if body.audience not in ("all", "recent", "lapsed"):
        raise HTTPException(400, "audience must be all, recent or lapsed")
    with db.session() as s:
        biz = _biz(s, owner)
        last = s.scalar(select(models.Campaign.created_at).where(models.Campaign.business_id == biz.id)
                        .order_by(models.Campaign.id.desc()).limit(1))
        if last and last > now(biz.timezone) - timedelta(hours=24):
            raise HTTPException(429, "One offer a day keeps customers from muting you. Try again tomorrow.")
        people = _audience(s, biz, body.audience)
        if not people:
            raise HTTPException(400, "Nobody in that group yet.")
        message = f"{text}\nReply STOP to stop offers."
        for c in people:
            notify.queue(s, biz, c.phone, "offer", message)
        s.add(models.Campaign(business_id=biz.id, text=text, audience=body.audience, sent_count=len(people),
                              created_at=now(biz.timezone)))
        return {"queued": len(people), "template_ready": bool(config.WHATSAPP_MARKETING_TEMPLATE)}


# ---------- monthly report ----------

@router.get("/report/monthly")
def monthly_report(month: str | None = None, owner: Owner = Depends(current_owner)):
    with db.session() as s:
        biz = _biz(s, owner)
        t = now(biz.timezone)
        if month:
            try:
                d = datetime.strptime(month, "%Y-%m")
            except ValueError:
                raise HTTPException(400, "month is YYYY-MM")
        else:
            d = t
        return metrics.monthly(s, biz, d.year, d.month)


# ---------- team (staff logins) and branches ----------

class TeamMember(BaseModel):
    name: str
    email: str


@router.get("/team")
def team(owner: Owner = Depends(owner_only)):
    with db.session() as s:
        rows = s.scalars(select(models.OwnerUser).where(models.OwnerUser.business_id == owner.business_id)
                         .order_by(models.OwnerUser.id)).all()
        return [{"id": u.id, "name": u.name, "email": u.email, "role": u.role or "owner", "you": u.id == owner.user_id}
                for u in rows]


@router.post("/team")
def add_member(body: TeamMember, owner: Owner = Depends(owner_only)):
    email = body.email.lower().strip()
    if "@" not in email:
        raise HTTPException(400, "Enter a valid email.")
    with db.session() as s:
        if s.scalar(select(models.OwnerUser.id).where(models.OwnerUser.email == email)):
            raise HTTPException(400, "That email already has a login.")
        password = secrets.token_urlsafe(9)
        s.add(models.OwnerUser(business_id=owner.business_id, email=email, name=body.name.strip()[:100], role="staff",
                               password_hash=auth.hash_password(password)))
    return {"email": email, "password": password}


@router.delete("/team/{uid}")
def remove_member(uid: int, owner: Owner = Depends(owner_only)):
    with db.session() as s:
        u = s.get(models.OwnerUser, uid)
        if not u or u.business_id != owner.business_id:
            raise HTTPException(404)
        if u.id == owner.user_id or (u.role or "owner") == "owner":
            raise HTTPException(400, "You can't remove the owner's login.")
        s.delete(u)
    return {"ok": True}


class Branch(BaseModel):
    name: str
    city: str = ""


class Switch(BaseModel):
    business_id: int


@router.post("/branches")
def add_branch(body: Branch, owner: Owner = Depends(owner_only)):
    if owner.user_id == 0:
        raise HTTPException(400, "Sign in as the owner to add a branch.")
    with db.session() as s:
        home = _biz(s, owner)
        biz = models.Business(slug=managed._slug(s, body.name), name=body.name.strip()[:200], kind=home.kind,
                              city=(body.city or home.city or "").strip(), timezone=home.timezone,
                              owner_name=home.owner_name, owner_phone=home.owner_phone, skills=home.skills,
                              plan=home.plan, languages=home.languages, voice=home.voice,
                              assistant_name=home.assistant_name, code=managed.make_code(s, body.name))
        onboarding.apply_template(biz)
        biz.trial_ends_at = now(biz.timezone) + timedelta(days=config.TRIAL_DAYS)
        s.add(biz)
        s.flush()
        s.add(models.Membership(user_id=owner.user_id, business_id=biz.id, role="owner"))
        return {"id": biz.id, "slug": biz.slug, "token": auth.make_token(owner.user_id, biz.id)}


@router.post("/auth/switch")
def switch_branch(body: Switch, owner: Owner = Depends(current_owner)):
    with db.session() as s:
        user = s.get(models.OwnerUser, owner.user_id) if owner.user_id else None
        if not user:
            raise HTTPException(400, "Sign in again.")
        ok = user.business_id == body.business_id or s.scalar(select(models.Membership.id).where(
            models.Membership.user_id == user.id, models.Membership.business_id == body.business_id))
        if not ok:
            raise HTTPException(403, "Not your shop.")
        return {"token": auth.make_token(user.id, body.business_id)}


# ---------- password reset by WhatsApp code ----------

class ResetRequest(BaseModel):
    email: str


class ResetConfirm(BaseModel):
    email: str
    code: str
    password: str


@router.post("/auth/reset/request")
def reset_request(body: ResetRequest, request: Request):
    ratelimit.limit(request, "reset", 5)
    generic = {"ok": True, "message": "If that email has an owner login, a 6-digit code was sent to the owner's WhatsApp."}
    with db.session() as s:
        user = s.scalar(select(models.OwnerUser).where(models.OwnerUser.email == body.email.lower().strip()))
        if not user or (user.role or "owner") != "owner":
            return generic
        biz = s.get(models.Business, user.business_id)
        if not biz or not biz.owner_phone:
            return generic
        t = now(biz.timezone)
        recent = s.scalar(select(func.count(models.ResetCode.id)).where(
            models.ResetCode.user_id == user.id, models.ResetCode.expires_at > t - timedelta(minutes=45))) or 0
        if recent >= 3:
            return generic
        code = f"{random.SystemRandom().randint(0, 999999):06d}"
        s.add(models.ResetCode(user_id=user.id, code_hash=auth.hash_password(code), expires_at=t + timedelta(minutes=15)))
        notify.queue(s, biz, biz.owner_phone, "otp", f"Your Alaap password reset code is {code}. It expires in 15 "
                                                     f"minutes. Don't share it with anyone.")
        return {**generic, "hint": f"WhatsApp ending {biz.owner_phone[-2:]}"}


@router.post("/auth/reset/confirm")
def reset_confirm(body: ResetConfirm, request: Request):
    ratelimit.limit(request, "reset-confirm", 10)
    if len(body.password) < 8:
        raise HTTPException(400, "Password needs at least 8 characters")
    with db.session() as s:
        user = s.scalar(select(models.OwnerUser).where(models.OwnerUser.email == body.email.lower().strip()))
        code = user and s.scalar(select(models.ResetCode).where(models.ResetCode.user_id == user.id,
                                                                models.ResetCode.used.is_(False))
                                 .order_by(models.ResetCode.id.desc()).limit(1))
        if not code or code.expires_at < now() or code.tries >= 5:
            raise HTTPException(400, "That code has expired. Ask for a new one.")
        code.tries += 1
        if not auth.verify_password(body.code.strip(), code.code_hash):
            raise HTTPException(400, "Wrong code.")
        code.used = True
        user.password_hash = auth.hash_password(body.password)
        return {"token": auth.make_token(user.id, user.business_id)}


# ---------- calendar feed (Google Calendar "From URL") ----------

@router.post("/calendar/token")
def calendar_token(owner: Owner = Depends(owner_only)):
    with db.session() as s:
        biz = _biz(s, owner)
        biz.calendar_token = secrets.token_urlsafe(24)
        return {"url": f"{config.PUBLIC_URL}/cal/{biz.calendar_token}.ics"}


@router.get("/calendar")
def calendar_info(owner: Owner = Depends(current_owner)):
    with db.session() as s:
        biz = _biz(s, owner)
        return {"url": f"{config.PUBLIC_URL}/cal/{biz.calendar_token}.ics" if biz.calendar_token else None}


def _ics_text(v: str) -> str:
    return str(v).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


@public_router.get("/cal/{token}.ics")
def calendar_feed(token: str):
    with db.session() as s:
        biz = s.scalar(select(models.Business).where(models.Business.calendar_token == token))
        if not biz or not token:
            raise HTTPException(404)
        t = now(biz.timezone)
        appts = s.scalars(select(models.Appointment).where(
            models.Appointment.business_id == biz.id, models.Appointment.status.in_(("booked", "done")),
            models.Appointment.start_at >= t - timedelta(days=14), models.Appointment.start_at < t + timedelta(days=90))
        ).all()
        stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Alaap//Bookings//EN", "CALSCALE:GREGORIAN",
                 f"X-WR-CALNAME:{_ics_text(biz.name)} bookings", f"X-WR-TIMEZONE:{biz.timezone}"]
        for a in appts:
            lines += ["BEGIN:VEVENT", f"UID:alaap-{a.id}@{config.PUBLIC_URL.split('//')[-1]}", f"DTSTAMP:{stamp}",
                      f"DTSTART;TZID={biz.timezone}:{a.start_at:%Y%m%dT%H%M%S}",
                      f"DTEND;TZID={biz.timezone}:{a.end_at:%Y%m%dT%H%M%S}",
                      f"SUMMARY:{_ics_text(f'{a.service.name} - {a.customer.name}')}",
                      f"DESCRIPTION:{_ics_text(f'With {a.staff.name}. Mobile {a.customer.phone}. Ref {a.ref}.')}",
                      "END:VEVENT"]
        lines.append("END:VCALENDAR")
    return Response("\r\n".join(lines) + "\r\n", media_type="text/calendar; charset=utf-8")


# ---------- CSV import / export (POS, Tally, spreadsheets) ----------

def _csv(rows, header) -> PlainTextResponse:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(header)
    w.writerows(rows)
    return PlainTextResponse(buf.getvalue(), media_type="text/csv; charset=utf-8")


@router.get("/export/products.csv")
def export_products(owner: Owner = Depends(current_owner)):
    with db.session() as s:
        biz = _biz(s, owner)
        return _csv([[p.name, p.price_inr, p.unit, "" if p.stock is None else p.stock, p.aliases or "",
                      "yes" if p.active else "no"] for p in biz.products],
                    ["name", "price_inr", "unit", "stock", "aliases", "active"])


@router.get("/export/orders.csv")
def export_orders(days: int = 30, owner: Owner = Depends(current_owner)):
    with db.session() as s:
        biz = _biz(s, owner)
        since = now(biz.timezone) - timedelta(days=max(1, min(days, 366)))
        rows = s.scalars(select(models.Order).where(models.Order.business_id == biz.id, models.Order.created_at >= since)
                         .order_by(models.Order.id)).all()
        return _csv([[o.created_at.strftime("%Y-%m-%d"), o.ref, o.customer.name, o.customer.phone,
                      "; ".join(f"{i.qty} x {i.name} @ {i.unit_price_inr}" for i in o.items),
                      o.subtotal_inr, o.delivery_fee_inr, o.total_inr, o.payment_method, o.payment_status, o.status]
                     for o in rows],
                    ["date", "order_ref", "customer", "phone", "items", "subtotal_inr", "delivery_inr", "total_inr",
                     "payment_method", "payment_status", "status"])


@router.post("/import/products")
async def import_products(file: UploadFile = File(...), owner: Owner = Depends(owner_only)):
    raw = await file.read()
    if len(raw) > 2 * 1024 * 1024:
        raise HTTPException(400, "CSV too large (2 MB max).")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        rows = list(reader)
    except Exception:
        raise HTTPException(400, "Couldn't read that file. Save it as CSV (UTF-8).")
    cols = {c.lower().strip(): c for c in (reader.fieldnames or [])}
    if "name" not in cols or not ({"price_inr", "price", "mrp", "rate"} & set(cols)):
        raise HTTPException(400, "The CSV needs a 'name' column and a 'price' column.")
    get = lambda r, *ks: next((str(r.get(cols[k], "")).strip() for k in ks if k in cols and str(r.get(cols[k], "")).strip()), "")
    added = updated = skipped = 0
    with db.session() as s:
        biz = _biz(s, owner)
        existing = {p.name.lower(): p for p in biz.products}
        for r in rows:
            name = get(r, "name")[:200]
            price = get(r, "price_inr", "price", "mrp", "rate").replace(",", "").replace("₹", "")
            try:
                price_v = int(round(float(price)))
            except ValueError:
                skipped += 1
                continue
            if not name or price_v <= 0:
                skipped += 1
                continue
            stock = get(r, "stock", "qty", "quantity")
            p = existing.get(name.lower())
            if not p:
                p = models.Product(business_id=biz.id, name=name, price_inr=price_v, active=True)
                s.add(p)
                existing[name.lower()] = p
                added += 1
            else:
                updated += 1
            p.price_inr, p.active = price_v, True
            p.unit = get(r, "unit") or p.unit or "1 pc"
            p.aliases = get(r, "aliases", "other names") or p.aliases
            if stock:
                try:
                    p.stock = int(float(stock))
                except ValueError:
                    pass
    return {"added": added, "updated": updated, "skipped": skipped}


# ---------- push notifications ----------

class PushSub(BaseModel):
    endpoint: str
    keys: dict


@router.get("/push/key")
def push_key(owner: Owner = Depends(current_owner)):
    return {"key": config.VAPID_PUBLIC_KEY if push.enabled() else None}


@router.post("/push/subscribe")
def push_subscribe(body: PushSub, owner: Owner = Depends(current_owner)):
    if not push.enabled():
        raise HTTPException(503, "Push isn't set up on this server (VAPID keys).")
    if owner.user_id == 0:
        raise HTTPException(400, "Sign in as the shop to get notifications.")
    with db.session() as s:
        sub = s.scalar(select(models.PushSubscription).where(models.PushSubscription.endpoint == body.endpoint))
        if not sub:
            sub = models.PushSubscription(endpoint=body.endpoint, user_id=owner.user_id, business_id=owner.business_id,
                                          p256dh=str(body.keys.get("p256dh", ""))[:200], auth=str(body.keys.get("auth", ""))[:100])
            s.add(sub)
        sub.user_id, sub.business_id = owner.user_id, owner.business_id
    return {"ok": True}


@router.post("/push/test")
def push_test(owner: Owner = Depends(current_owner)):
    return {"sent": push.send_to_business(owner.business_id, "Alaap", "Notifications are on. You'll hear about new "
                                                                        "bookings, orders and complaints here.")}


# ---------- voice in Ask Alaap ----------

@router.post("/owner-chat/{cid}/voice")
async def owner_chat_voice(cid: int, audio: UploadFile = File(...), owner: Owner = Depends(current_owner)):
    import asyncio

    from .. import speech
    from ..spoken import for_speech

    gn = speech.provider()
    if not gn:
        raise HTTPException(503, "Voice needs GNANI_API_KEY")
    with db.session() as s:
        c = s.get(models.Conversation, cid)
        if not c or c.business_id != owner.business_id or not c.is_owner:
            raise HTTPException(404)
        biz = s.get(models.Business, owner.business_id)
        voice, speed = biz.voice, biz.speech_speed
    data = await audio.read()
    if len(data) > 3 * 1024 * 1024:
        raise HTTPException(413, "Keep voice messages under 30 seconds.")
    heard = await asyncio.to_thread(gn.transcribe, data, audio.filename or "audio.wav", audio.content_type or "audio/wav")
    if not heard.text:
        return {"heard": "", "text": "Maaf kijiye, awaaz saaf nahi aayi. Phir se boliye?", "audio": None}
    r = await asyncio.to_thread(get_engine().reply, cid, heard.text)
    wav = await asyncio.to_thread(gn.synthesize, for_speech(r.text), sample_rate=24000, container="wav", voice=voice,
                                  speed=speed)
    return {"heard": heard.text, "text": r.text, "audio": base64.b64encode(wav).decode()}


# ---------- soundbox mode ----------
# The Soundbox page polls the feed and speaks each new announcement in the assistant's Gnani voice.

_sb_audio: dict[tuple[int, str | None, float | None], bytes] = {}


def _sb_item(x: models.Announcement) -> dict:
    return {"id": x.id, "kind": x.kind, "text": x.text, "created": x.created_at.strftime(FMT)}


@router.get("/soundbox/feed")
def soundbox_feed(after: int | None = None, owner: Owner = Depends(current_owner)):
    """No `after` (page just opened): recent history and the cursor, nothing to speak.
    after=N: announcements since N, oldest first, to be spoken."""
    with db.session() as s:
        q = select(models.Announcement).where(models.Announcement.business_id == owner.business_id)
        if after is None:
            rows = s.scalars(q.order_by(models.Announcement.id.desc()).limit(8)).all()
            return {"last": rows[0].id if rows else 0, "items": [], "recent": [_sb_item(x) for x in rows]}
        rows = s.scalars(q.where(models.Announcement.id > after).order_by(models.Announcement.id).limit(20)).all()
        return {"last": rows[-1].id if rows else after, "items": [_sb_item(x) for x in rows], "recent": []}


@router.get("/soundbox/{aid}/audio")
async def soundbox_audio(aid: int, owner: Owner = Depends(current_owner)):
    import asyncio

    from .. import speech
    from ..spoken import for_speech

    with db.session() as s:
        item = s.get(models.Announcement, aid)
        if not item or item.business_id != owner.business_id:
            raise HTTPException(404)
        biz = _biz(s, owner)
        text, voice, speed = item.text, biz.voice, biz.speech_speed
    key = (aid, voice, speed)
    if key not in _sb_audio:
        gn = speech.provider()
        if not gn:
            raise HTTPException(503, "Voice isn't set up (GNANI_API_KEY).")
        try:
            _sb_audio[key] = await asyncio.to_thread(gn.synthesize, for_speech(text), sample_rate=24000,
                                                     container="wav", voice=voice, speed=speed)
        except Exception:
            raise HTTPException(502, "Couldn't make the voice right now.")
        while len(_sb_audio) > 200:
            _sb_audio.pop(next(iter(_sb_audio)))
    return Response(_sb_audio[key], media_type="audio/wav", headers={"Cache-Control": "private, max-age=86400"})


@router.post("/soundbox/summary")
def soundbox_summary(owner: Owner = Depends(current_owner)):
    from .. import announce

    with db.session() as s:
        return _sb_item(announce.summary(s, _biz(s, owner)))


@router.post("/soundbox/test")
def soundbox_test(owner: Owner = Depends(current_owner)):
    from .. import announce

    with db.session() as s:
        return _sb_item(announce.add(s, _biz(s, owner), "test",
                                     "Soundbox chalu hai. Nayi booking, order ya payment aate hi yahan sunai dega."))
