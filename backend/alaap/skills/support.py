"""Enquiries (answer from the profile, offer a callback) and complaints / handoff."""

import difflib
from datetime import timedelta

from sqlalchemy import select

from .. import announce, models, notify
from ..scheduling import hours_on
from .base import Context, Skill, Tool, ToolError, business, normalise_phone


def _ticket(ctx: Context, s, kind: str, issue: str, name=None, phone=None, urgency="normal") -> models.Ticket:
    p = normalise_phone(phone) or normalise_phone(ctx.caller_phone)
    if not p:
        raise ToolError("Need a 10-digit mobile number so the owner can call back. Ask for it.")
    t = models.Ticket(business_id=ctx.business_id, kind=kind, name=name, phone=p, issue=issue,
                      urgency=urgency if urgency in ("low", "normal", "urgent") else "normal",
                      conversation_id=ctx.conversation_id, created_at=ctx.now())
    s.add(t)
    s.flush()
    return t


def request_callback(ctx, s, reason, name=None, phone=None):
    t = _ticket(ctx, s, "callback", reason, name, phone)
    biz = business(s, ctx)
    notify.owner_alert(s, biz, f"Callback wanted: {name or 'customer'} ({t.phone}): {reason}")
    announce.alert(s, biz, "callback", name)
    ctx.outcome = ctx.outcome or "callback"
    return {"done": "callback_logged", "say": "The owner will call back."}


def log_complaint(ctx, s, issue, urgency="normal", name=None, phone=None):
    t = _ticket(ctx, s, "complaint", issue, name, phone, urgency)
    biz = business(s, ctx)
    tag = "URGENT complaint" if t.urgency == "urgent" else "Complaint"
    notify.owner_alert(s, biz, f"{tag} from {name or 'customer'} ({t.phone}): {issue}")
    announce.alert(s, biz, "urgent" if t.urgency == "urgent" else "complaint", name)
    ctx.outcome = "complaint"
    if t.urgency == "urgent" and ctx.channel == "phone":
        ctx.handoff = True
        return {"done": "complaint_logged", "transfer": True,
                "say": "Tell the caller you are connecting them to the owner now."}
    return {"done": "complaint_logged", "say": "Logged; the owner has been told and will call back."}


def note_unknown_question(ctx, s, question):
    """The learning loop: Riya couldn't answer, so the owner is asked once; their answer becomes a saved fact."""
    q = " ".join(str(question).split())[:300]
    if not q:
        raise ToolError("Give the question in English.")
    open_qs = s.scalars(select(models.Question).where(models.Question.business_id == ctx.business_id,
                                                      models.Question.status == "open")).all()
    same = next((x for x in open_qs if difflib.SequenceMatcher(None, x.text.lower(), q.lower()).ratio() > 0.8), None)
    if same:
        same.asked += 1
        return {"done": "already_asked_owner", "say": "Say you'll check with the owner; offer a callback."}
    item = models.Question(business_id=ctx.business_id, text=q, customer_phone=normalise_phone(ctx.caller_phone),
                           conversation_id=ctx.conversation_id, created_at=ctx.now())
    s.add(item)
    s.flush()
    notify.owner_alert(s, business(s, ctx), f"Riya couldn't answer a customer: \"{q}\" (Q{item.id}). "
                                            f"Reply here with the answer, like \"Q{item.id}: ...\", and she'll remember it.")
    return {"done": "owner_asked", "say": "Say you'll check with the owner; offer a callback if they want one."}


def record_feedback(ctx, s, rating, comment=None):
    """A customer rating a visit (usually a reply to the feedback request). Happy -> review link; unhappy -> owner."""
    try:
        r = int(rating)
    except (TypeError, ValueError):
        raise ToolError("rating must be a number from 1 to 5")
    if not 1 <= r <= 5:
        raise ToolError("rating must be from 1 to 5")
    biz = business(s, ctx)
    phone = normalise_phone(ctx.caller_phone)
    fb = models.Feedback(business_id=biz.id, phone=phone, rating=r, comment=(comment or "")[:500] or None,
                         conversation_id=ctx.conversation_id, created_at=ctx.now())
    s.add(fb)
    s.flush()
    if r <= 3:
        notify.owner_alert(s, biz, f"Feedback {r}/5 from {phone or 'a customer'}" + (f': "{comment}"' if comment else "")
                           + ". Worth a call.")
        return {"done": "feedback_saved", "say": "Thank them, apologise sincerely and say the owner will look into it."}
    recent = phone and s.scalar(select(models.Feedback.id).where(
        models.Feedback.business_id == biz.id, models.Feedback.phone == phone, models.Feedback.review_link_sent.is_(True),
        models.Feedback.created_at >= ctx.now() - timedelta(days=90)))
    if biz.google_review_url and not recent:
        fb.review_link_sent = True
        return {"done": "feedback_saved", "review_link": biz.google_review_url,
                "say": "Thank them warmly and ask, politely and once, if they'd leave a Google review at review_link "
                       "(give the link in full)."}
    return {"done": "feedback_saved", "say": "Thank them warmly."}


def transfer_to_owner(ctx, s, reason):
    """Live handoff on a phone call: the call continues to the owner's phone (Exotel Connect applet)."""
    if ctx.channel != "phone":
        raise ToolError("Transfers only work on phone calls. Offer a callback (request_callback) instead.")
    biz = business(s, ctx)
    now = ctx.now()
    hours = hours_on(s, biz, now.date())
    if not hours or not (hours[0] <= now < hours[1]):
        raise ToolError("The shop is closed right now, so nobody can take the call. Offer a callback instead.")
    _ticket(ctx, s, "callback", f"Transferred to the owner: {reason}")  # logged even if nobody picks up
    ctx.handoff = True
    ctx.outcome = ctx.outcome or "callback"
    return {"done": "transferring", "say": "Say you're connecting them to the owner now, in one short line."}


ENQUIRIES = Skill(
    key="enquiries",
    name="Enquiries",
    goal="Answer questions about prices, hours, location, services, products and staff.",
    fields=["the question"],
    rules=[
        "Answer only from the business profile. If the answer is not there, call note_unknown_question with the "
        "question in English (the owner is asked and you'll know next time), say you'll check, and offer a callback "
        "(request_callback). Never guess prices, offers or availability.",
        "If a customer gives a rating or says how their visit was (often a reply to our feedback message), call "
        "record_feedback with the rating 1-5 (estimate it from their words if they give none) and follow its 'say'.",
    ],
    tools=[Tool("request_callback", "Ask the owner to call the customer back.",
                {"reason": {"type": "string", "description": "What the customer wants, in English"},
                 "name": {"type": "string"},
                 "phone": {"type": "string", "description": "10-digit mobile; leave out to use the caller's"}},
                ["reason"], request_callback),
           Tool("note_unknown_question", "A question the profile can't answer: ask the owner so you know next time.",
                {"question": {"type": "string", "description": "The customer's question, in English"}},
                ["question"], note_unknown_question),
           Tool("record_feedback", "Save a customer's rating of their visit.",
                {"rating": {"type": "integer", "description": "1 (bad) to 5 (great)"},
                 "comment": {"type": "string", "description": "What they said, in English"}},
                ["rating"], record_feedback)],
)

COMPLAINTS = Skill(
    key="complaints",
    name="Complaints and handoff",
    goal="Handle unhappy customers and anything that needs a human.",
    fields=["the issue", "how urgent it is"],
    rules=[
        "Apologise sincerely once, don't argue, don't promise refunds or discounts.",
        "Log it with log_complaint. Urgency 'urgent' only for safety, health, or a customer stuck right now "
        "(e.g. wrong medicine, order not delivered and waiting); on a phone call that transfers to the owner.",
        "If a caller on the phone insists on talking to a person, use transfer_to_owner (only works while the shop "
        "is open); otherwise log a callback, or a complaint if they are unhappy.",
    ],
    tools=[Tool("log_complaint", "Record a complaint and alert the owner on WhatsApp.",
                {"issue": {"type": "string", "description": "The problem, in English"},
                 "urgency": {"type": "string", "enum": ["low", "normal", "urgent"]},
                 "name": {"type": "string"},
                 "phone": {"type": "string", "description": "10-digit mobile; leave out to use the caller's"}},
                ["issue"], log_complaint),
           Tool("transfer_to_owner", "Phone calls only: connect the caller to the owner now (shop must be open).",
                {"reason": {"type": "string", "description": "Why, in English"}}, ["reason"], transfer_to_owner)],
)
