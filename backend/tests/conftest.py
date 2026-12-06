import pytest

from alaap import ratelimit


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    """Each test starts with empty rate-limit counters (they're per minute, and tests run within one)."""
    ratelimit._counts.clear()
    yield


@pytest.fixture(autouse=True)
def no_real_phone_or_whatsapp(monkeypatch):
    """Tests never place real Exotel calls or send WhatsApp messages, even when .env holds live keys."""
    from alaap import config

    for name in ("EXOTEL_SID", "EXOTEL_API_KEY", "EXOTEL_API_TOKEN", "EXOTEL_FLOW_ID", "WHATSAPP_TOKEN"):
        monkeypatch.setattr(config, name, None)
    yield
