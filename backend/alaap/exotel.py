"""Exotel REST: outbound calls (appointment reminders). Inbound calls use the Voicebot WebSocket (channels/voice.py).

Needs EXOTEL_SID, EXOTEL_API_KEY, EXOTEL_API_TOKEN and EXOTEL_FLOW_ID (an Exotel flow whose first applet is the same
Voicebot URL). Not yet tested against a live Exotel account."""

import logging

import httpx

from . import config
from .state import store

log = logging.getLogger("alaap.exotel")


def can_call() -> bool:
    return bool(config.EXOTEL_SID and config.EXOTEL_API_KEY and config.EXOTEL_API_TOKEN and config.EXOTEL_FLOW_ID)


def remember_outbound(phone: str, purpose: dict) -> None:
    """The Voicebot socket for an outbound call can't carry our data, so it finds the purpose by the customer's number."""
    store().set(f"outbound:{phone[-10:]}", purpose)


def outbound_purpose(*numbers: str | None) -> dict | None:
    for n in numbers:
        digits = "".join(ch for ch in (n or "") if ch.isdigit())
        if len(digits) >= 10:
            p = store().get(f"outbound:{digits[-10:]}")
            if p:
                store().delete(f"outbound:{digits[-10:]}")
                return p
    return None


def place_call(to: str, caller_id: str, purpose: dict) -> str:
    """Ask Exotel to call `to` from the shop's ExoPhone and connect it to the Voicebot flow. Returns the call SID."""
    remember_outbound(to, purpose)
    url = f"https://{config.EXOTEL_SUBDOMAIN}/v1/Accounts/{config.EXOTEL_SID}/Calls/connect.json"
    flow = f"http://my.exotel.com/{config.EXOTEL_SID}/exoml/start_voice/{config.EXOTEL_FLOW_ID}"
    r = httpx.post(url, auth=(config.EXOTEL_API_KEY, config.EXOTEL_API_TOKEN), timeout=20,
                   data={"From": to, "CallerId": caller_id, "Url": flow, "CallType": "trans",
                         "CustomField": f"{purpose.get('kind')}:{purpose.get('appointment_id', '')}"})
    r.raise_for_status()
    return (r.json().get("Call") or {}).get("Sid", "")
