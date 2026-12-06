"""Soundbox mode: short spoken announcements for the shop counter.

The owner keeps the dashboard's Soundbox page open on a phone or tablet by the counter (often next to the UPI
soundbox they already have). New bookings, orders, UPI payments and anything urgent are said out loud in the
assistant's own Gnani voice, so an owner with their hands full never has to look at a screen.

Lines are Hinglish with digits; spoken.for_speech turns "6:30" into "saade chhe baje" and "Rs 450" into
"chaar sau pachaas rupaye" before Gnani speaks them, exactly as on calls."""

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models
from .timeutil import now

MONTHS = "January February March April May June July August September October November December".split()


def add(s: Session, biz: models.Business, kind: str, text: str) -> models.Announcement:
    item = models.Announcement(business_id=biz.id, kind=kind, text=text, created_at=now(biz.timezone))
    s.add(item)
    s.flush()
    return item


def _first(name: str | None) -> str:
    return (name or "").strip().split(" ")[0] or "customer"


def _service(name: str) -> str:
    return name.split("(")[0].strip()  # "Haircut (men)" -> "Haircut"


def when(biz: models.Business, at: datetime) -> str:
    """'kal shaam 6:30 baje', 'aaj subah 11:00 baje', '14 November dopahar 2:00 baje'."""
    today = now(biz.timezone).date()
    d = (at.date() - today).days
    day = {0: "aaj", 1: "kal", 2: "parson"}.get(d, f"{at.day} {MONTHS[at.month - 1]}")
    h = at.hour
    part = "subah" if h < 12 else "dopahar" if h < 16 else "shaam" if h < 20 else "raat"
    return f"{day} {part} {h % 12 or 12}:{at.minute:02d} baje"


def booking(s: Session, biz: models.Business, appt: models.Appointment, kind: str = "booking") -> None:
    who, svc, at = _first(appt.customer.name), _service(appt.service.name), when(biz, appt.start_at)
    text = {"booking": f"Nayi booking aayi hai! {who}, {at}, {svc}.",
            "booking_change": f"Booking badal gayi hai: {who}, ab {at}, {svc}.",
            "booking_cancel": f"Booking cancel ho gayi hai: {who}, {at}, {svc}."}[kind]
    add(s, biz, kind, text)


def order(s: Session, biz: models.Business, o: models.Order) -> None:
    n = sum(i.qty for i in o.items)
    pay = "UPI se payment aayega" if o.payment_method == "upi" else "cash on delivery"
    add(s, biz, "order", f"Naya order {o.ref} aaya hai! {n} saamaan, Rs {o.total_inr} ka, {pay}.")


def paid(s: Session, biz: models.Business, o: models.Order) -> None:
    add(s, biz, "paid", f"Order {o.ref} ka payment aa gaya hai: Rs {o.total_inr} prapt hue.")


def missed_call(s: Session, biz: models.Business, assistant: str) -> None:
    add(s, biz, "missed_call", f"Ek missed call aayi thi, par {assistant} ne unhe WhatsApp bhej diya hai.")


def alert(s: Session, biz: models.Business, kind: str, name: str | None = None) -> None:
    who = _first(name) if name else "ek customer"
    text = {"complaint": f"Dhyaan dijiye! {who} ki shikayat aayi hai. Phone par dekh lijiye.",
            "urgent": f"Zaroori! {who} ki shikayat aayi hai. Abhi phone dekh lijiye.",
            "callback": f"{who} ko callback chahiye. Phone par number hai.",
            "upset": "Dhyaan dijiye! Ek customer naraaz hai. Phone par dekh lijiye."}[kind]
    add(s, biz, "alert", text)


def summary(s: Session, biz: models.Business) -> models.Announcement:
    """Today so far, for the 'Aaj ka hisaab' button."""
    start = datetime.combine(now(biz.timezone).date(), datetime.min.time())
    end = start + timedelta(days=1)
    bookings = s.scalar(select(func.count(models.Appointment.id)).where(
        models.Appointment.business_id == biz.id, models.Appointment.created_at >= start,
        models.Appointment.created_at < end, models.Appointment.status != "cancelled")) or 0
    orders = s.scalar(select(func.count(models.Order.id)).where(
        models.Order.business_id == biz.id, models.Order.created_at >= start, models.Order.created_at < end)) or 0
    upi = s.scalar(select(func.sum(models.Order.total_inr)).where(
        models.Order.business_id == biz.id, models.Order.updated_at >= start, models.Order.updated_at < end,
        models.Order.payment_status == "paid")) or 0
    chats = s.scalar(select(func.count(models.Conversation.id)).where(
        models.Conversation.business_id == biz.id, models.Conversation.started_at >= start,
        models.Conversation.started_at < end)) or 0
    if not (chats or bookings or orders or upi):
        return add(s, biz, "summary", "Aaj abhi tak koi call, booking ya order nahi aaya hai.")
    parts = [f"Aaj ab tak {chats} {'customer' if chats == 1 else 'customers'} se baat hui",
             f"{bookings} {'booking' if bookings == 1 else 'bookings'}",
             f"{orders} {'order' if orders == 1 else 'orders'}"]
    text = ", ".join(parts) + (f", aur UPI se Rs {upi} aaye." if upi else ".")
    return add(s, biz, "summary", text)
