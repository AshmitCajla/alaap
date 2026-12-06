"""Web push for the installable owner app: new bookings, orders, complaints and alerts reach the owner's phone.

Needs VAPID keys (python -m alaap.admin vapid-keys) in VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY / VAPID_SUBJECT."""

import base64
import json
import logging
import threading

from sqlalchemy import select

from . import config, db, models

log = logging.getLogger("alaap.push")


def enabled() -> bool:
    return bool(config.VAPID_PUBLIC_KEY and config.VAPID_PRIVATE_KEY)


def generate_keys() -> tuple[str, str]:
    """(public application-server key, private key), both base64url as browsers and pywebpush expect."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    raw_priv = key.private_numbers().private_value.to_bytes(32, "big")
    raw_pub = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    b64 = lambda b: base64.urlsafe_b64encode(b).decode().rstrip("=")
    return b64(raw_pub), b64(raw_priv)


def send_to_business(business_id: int, title: str, body: str, url: str = "/") -> int:
    if not enabled():
        return 0
    from pywebpush import WebPushException, webpush

    sent = 0
    with db.session() as s:
        subs = s.scalars(select(models.PushSubscription).where(models.PushSubscription.business_id == business_id)).all()
        for sub in subs:
            try:
                webpush({"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
                        json.dumps({"title": title, "body": body[:240], "url": url}),
                        vapid_private_key=config.VAPID_PRIVATE_KEY,
                        vapid_claims={"sub": config.VAPID_SUBJECT}, timeout=10)
                sent += 1
            except WebPushException as e:
                if getattr(e, "response", None) is not None and e.response.status_code in (404, 410):
                    s.delete(sub)  # the phone unsubscribed or the app was removed
                else:
                    log.warning("push failed: %s", e)
            except Exception as e:
                log.warning("push failed: %s", e)
    return sent


def notify_later(business_id: int, title: str, body: str, url: str = "/") -> None:
    """Fire-and-forget, so a slow push service never delays a call or a message."""
    if enabled():
        threading.Thread(target=send_to_business, args=(business_id, title, body, url), daemon=True).start()
