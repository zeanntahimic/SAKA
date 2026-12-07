"""Infrastructure Services: SMS Service (CLAUDE.md sections 3 and 5, Lab 11).

Sends one text message and asks how it went. Two senders behind the same interface:

  * MockSmsService: sends nothing, only logs. The default, so tests and laptops without a
    gateway phone still work.
  * SmsGateService: the Android-to-SIM SMS gateway from Lab 11, using the "SMS Gateway for
    Android" app (sms-gate.app) in Local Server mode. The backend calls the phone directly at
    http://<phone IP>:8080, so the gateway phone and the laptop must be on the same Wi-Fi.
    The SIM in that phone pays for the texts; SAKA stays free for farmers.

Which one is used comes from backend/.env:
    SMS_PROVIDER=mock            (default)
    SMS_PROVIDER=smsgate
    SMS_GATE_URL=http://192.168.1.50:8080     (shown in the app under "Local Server")
    SMS_GATE_USERNAME=...                     (shown in the app)
    SMS_GATE_PASSWORD=...                     (shown in the app)

This service only sends. Saving each text in sms_messages, the 30-minute retries (at most 3 tries),
the "Reply STOP to stop" ending and the 160-character limit belong to the SMS Alerts subsystem (UC10).
"""

import logging
import os
import re
import uuid
from dataclasses import dataclass

import httpx

log = logging.getLogger("saka.sms")

TIMEOUT_SECONDS = 15

# Gateway states (sms-gate.app): Pending -> Processed -> Sent -> Delivered, or Failed / Cancelled.
DONE_OK = {"Sent", "Delivered"}
DONE_FAILED = {"Failed", "Cancelled"}


@dataclass
class SmsResult:
    ok: bool                       # the gateway accepted the text
    gateway_id: str | None = None  # the gateway's id for this text, used to ask its state later
    state: str | None = None       # e.g. Pending, Sent, Delivered, Failed
    error: str | None = None       # why it was not accepted


def to_e164(phone: str) -> str:
    """Philippine mobile numbers in the form the gateway wants: 09171234567 / 9171234567 -> +639171234567."""
    digits = re.sub(r"\D", "", phone)
    if digits.startswith("63"):
        digits = digits[2:]
    elif digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"9\d{9}", digits):
        raise ValueError(f"Not a Philippine mobile number: {phone}")
    return "+63" + digits


class MockSmsService:
    """Sends nothing. Writes the text to the log so it can be read during demos and tests."""

    name = "mock"

    def send(self, phone: str, text: str) -> SmsResult:
        log.info("Mock SMS to %s: %s", to_e164(phone), text)
        return SmsResult(ok=True, gateway_id=f"mock-{uuid.uuid4().hex[:12]}", state="Sent")

    def state(self, gateway_id: str) -> str | None:
        return "Sent"


class SmsGateService:
    """SMS Gateway for Android, Local Server mode (docs.sms-gate.app/getting-started/local-server)."""

    name = "smsgate"

    def __init__(self, base_url: str, username: str, password: str):
        self.base_url = base_url.rstrip("/")
        self.auth = (username, password)

    def send(self, phone: str, text: str) -> SmsResult:
        try:
            number = to_e164(phone)
        except ValueError as problem:
            return SmsResult(ok=False, error=str(problem))
        body = {"textMessage": {"text": text}, "phoneNumbers": [number], "withDeliveryReport": True}
        try:
            response = httpx.post(f"{self.base_url}/message", json=body, auth=self.auth, timeout=TIMEOUT_SECONDS)
        except httpx.HTTPError as problem:
            # Phone off, not on the same Wi-Fi, or the app's server is stopped.
            return SmsResult(ok=False, error=f"Could not reach the SMS gateway phone ({problem.__class__.__name__}).")
        if response.status_code == 401:
            return SmsResult(ok=False, error="The SMS gateway username or password is wrong.")
        if response.status_code >= 400:
            return SmsResult(ok=False, error=f"The SMS gateway said {response.status_code}: {response.text[:200]}")
        data = response.json() if response.content else {}
        return SmsResult(ok=True, gateway_id=data.get("id"), state=data.get("state"))

    def state(self, gateway_id: str) -> str | None:
        """The text's current state, or None if the phone cannot be asked right now."""
        try:
            response = httpx.get(f"{self.base_url}/message/{gateway_id}", auth=self.auth, timeout=TIMEOUT_SECONDS)
            response.raise_for_status()
        except httpx.HTTPError:
            log.warning("Could not ask the SMS gateway for the state of %s", gateway_id)
            return None
        return response.json().get("state")


def get_sms_service() -> MockSmsService | SmsGateService:
    """The sender chosen in backend/.env (SMS_PROVIDER). Falls back to the mock if settings are missing."""
    provider = os.getenv("SMS_PROVIDER", "mock").strip().lower()
    if provider == "smsgate":
        url, user, password = (os.getenv(name, "").strip() for name in ("SMS_GATE_URL", "SMS_GATE_USERNAME", "SMS_GATE_PASSWORD"))
        if url and user and password:
            return SmsGateService(url, user, password)
        log.warning("SMS_PROVIDER=smsgate but SMS_GATE_URL / _USERNAME / _PASSWORD are not all set: using the mock")
    return MockSmsService()
