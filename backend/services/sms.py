"""Infrastructure Services: SMS Service (CLAUDE.md sections 3 and 5, Lab 11 / Lab 12).

Sends texts through SMSGate ("SMS Gateway for Android", sms-gate.app): the Android-to-SIM SMS
gateway from Lab 11. The SIM in the gateway phone pays for the texts; SAKA stays free for farmers.

How texts are sent is chosen in backend/.env (only a .env change and a backend restart to switch):
    SMS_MODE=mock    nothing is sent; the text is logged and saved in sms_messages as "mocked"
    SMS_MODE=local   the gateway phone on the same Wi-Fi:  SMS_LOCAL_URL / _USER / _PASS
    SMS_MODE=cloud   SMSGate's cloud server (default):    SMS_CLOUD_URL / _USER / _PASS
    SMS_SEND_DELAY_SECONDS  wait between texts when many are sent at once (default 2)
Both gateways take the same request: POST {url}/message, and GET {url}/message/{id} for its state.
Passwords are read from .env only: never written in code, never logged.

Rules (CLAUDE.md "SMS"):
  * One text is at most 160 characters (GSM-7) and ends with the STOP line in its language
    ("Reply STOP to stop"; the word STOP stays English). Texts are shortened, never split:
    the text before the STOP line may use at most 136 characters (less if the STOP line is longer);
    a longer text is replaced by the short "open the app" text.
  * A network error or a gateway error 5xx is tried again right away, at most 2 more times
    (never on 4xx: a wrong number or password does not get better by asking again).
  * A text that still fails is tried again every 30 minutes, at most 3 tries in all
    (retry_due, run by the Scheduler); after the 3rd failed try the SMS Alerts subsystem tells
    the user by push and in-app banner.
"""

import logging
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import httpx

from data import sms_messages
from services import clock, sms_texts
from services.otp import normalize_phone

log = logging.getLogger("saka.sms")

MOCK, LOCAL, CLOUD = "mock", "local", "cloud"
DEFAULT_CLOUD_URL = "https://api.sms-gate.app/3rdparty/v1"
TIMEOUT_SECONDS = 10
QUICK_RETRIES = 2              # extra tries right away, on network errors and 5xx only
QUICK_RETRY_WAIT_SECONDS = 2
RETRY_EVERY = timedelta(minutes=30)
MAX_TRIES = 3                  # 30-minute tries, the first one included
SMS_LIMIT = 160
BODY_LIMIT = 136               # leaves room for " Reply STOP to stop"

# sms_messages.status
QUEUED, PENDING, SENT, DELIVERED, FAILED, MOCKED = "queued", "pending", "sent", "delivered", "failed", "mocked"
# SMSGate states -> ours
GATEWAY_STATES = {"Pending": PENDING, "Processed": PENDING, "Sent": SENT, "Delivered": DELIVERED, "Failed": FAILED}

TEST = "test"  # purpose of the admin test text: never retried, nobody is notified
LOGIN_CODE = "login code"  # sign-up / log in codes (services/otp.py): never retried, code hidden in logs
STOP_REPLY = "stop reply"  # the one confirmation after a STOP reply: never retried

# The characters one GSM-7 text can carry (basic set). Anything else is replaced or left out,
# so a text never turns into a 70-character Unicode text.
GSM7 = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?"
    "¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
# The GSM-7 extension characters: allowed, but each one counts as 2 of the 160 (e.g. "[DEMO]").
GSM7_EXTENSION = set("^{}\\[~]|€")
REPLACE = {"–": "-", "—": "-", "‘": "'", "’": "'", "“": '"', "”": '"', "…": "...", "°": " deg", "·": "-", " ": " "}


class InvalidPhone(ValueError):
    pass


class GatewayError(Exception):
    """The gateway did not take the text. The message is safe to save and show (no passwords)."""


@dataclass(frozen=True)
class SmsSettings:
    mode: str
    url: str
    user: str
    password: str = field(repr=False)   # never printed
    delay_seconds: float = 2.0

    @property
    def configured(self) -> bool:
        return self.mode == MOCK or bool(self.url and self.user and self.password)


def settings() -> SmsSettings:
    """Read the SMS settings from the environment (backend/.env, loaded by config.py)."""
    mode = os.getenv("SMS_MODE", CLOUD).strip().lower()
    if mode not in (MOCK, LOCAL, CLOUD):
        log.warning("SMS_MODE=%r is not mock, local or cloud: using mock", mode)
        mode = MOCK
    try:
        delay = max(0.0, float(os.getenv("SMS_SEND_DELAY_SECONDS", "2")))
    except ValueError:
        delay = 2.0
    if mode == MOCK:
        return SmsSettings(MOCK, "", "", "", delay)
    prefix = "SMS_CLOUD_" if mode == CLOUD else "SMS_LOCAL_"
    default_url = DEFAULT_CLOUD_URL if mode == CLOUD else ""
    return SmsSettings(
        mode,
        (os.getenv(prefix + "URL") or default_url).strip().rstrip("/"),
        os.getenv(prefix + "USER", "").strip(),
        os.getenv(prefix + "PASS", "").strip(),
        delay,
    )


# --- Phone numbers and text --------------------------------------------------------------------------


def to_e164(phone: str) -> str:
    """09171234567 / 9171234567 / +63 917 123 4567 -> +639171234567. Only digits count:
    placeholders such as +639XXXXXXXXX or numbers of the wrong length are refused."""
    number = normalize_phone(phone or "")
    if number is None:
        raise InvalidPhone("Not a valid Philippine mobile number")
    return number


def mask(phone: str | None) -> str:
    """+639171234567 -> +63917****567, for the log."""
    if not phone or len(phone) < 8:
        return "***"
    return phone[:6] + "****" + phone[-3:]


def to_gsm7(text: str) -> str:
    for old, new in REPLACE.items():
        text = text.replace(old, new)
    return "".join(char for char in text if char in GSM7 or char in GSM7_EXTENSION)


def sms_length(text: str) -> int:
    """How much of the 160 a text uses: extension characters ([ ] { } ...) count twice."""
    return len(text) + sum(1 for char in text if char in GSM7_EXTENSION)


def with_stop_line(body: str, language: str | None, fallback: str | None = None) -> str:
    """The final text: body + " " + STOP line, at most 160 characters. A body that is too long is
    replaced by `fallback` (or the "open the app to read it" text); it is never split."""
    stop = sms_texts.text(language, "stopLine")
    limit = min(BODY_LIMIT, SMS_LIMIT - len(stop) - 1)
    body = to_gsm7(body).strip()
    if sms_length(body) > limit:
        body = to_gsm7(fallback or "").strip()
        if not body or sms_length(body) > limit:
            body = to_gsm7(sms_texts.text(language, "tooLong"))
    return f"{body} {stop}"


# --- Talking to the gateway --------------------------------------------------------------------------


def _connection_hint(cfg: SmsSettings) -> str:
    if cfg.mode == CLOUD:
        return "Could not reach the SMS gateway: check the internet and that SMSGate's Cloud server is on."
    return "Could not reach the SMS gateway phone: check the phone's Local address and SMS_LOCAL_URL."


def _request(cfg: SmsSettings, method: str, path: str, body: dict | None = None) -> httpx.Response:
    """One call to the gateway, tried again right away (at most 2 more times) on network errors and 5xx."""
    if not cfg.configured:
        raise GatewayError(f"SMS_MODE={cfg.mode} but its URL, user or password is missing in .env")
    problem = ""
    for attempt in range(QUICK_RETRIES + 1):
        if attempt:
            time.sleep(QUICK_RETRY_WAIT_SECONDS)
        try:
            response = httpx.request(
                method, f"{cfg.url}{path}", json=body, auth=(cfg.user, cfg.password), timeout=TIMEOUT_SECONDS
            )
        except httpx.TransportError as error:  # no connection, timeout, ...
            problem = f"{_connection_hint(cfg)} ({error.__class__.__name__})"
            log.warning(problem)
            continue
        if response.status_code >= 500:
            problem = f"The SMS gateway had an error ({response.status_code})."
            log.warning(problem)
            continue
        if response.status_code == 401:
            log.error("SMS gateway auth failed, check .env (SMS_%s_USER / SMS_%s_PASS)", cfg.mode.upper(), cfg.mode.upper())
            raise GatewayError("SMS gateway auth failed, check .env")
        if response.status_code >= 400:
            raise GatewayError(f"The SMS gateway refused the text ({response.status_code}): {response.text[:200]}")
        return response
    raise GatewayError(problem)


def _post_text(cfg: SmsSettings, number: str, text: str) -> tuple[str | None, str]:
    """Hand one text to the gateway. Returns (gateway_message_id, our status)."""
    response = _request(cfg, "POST", "/message", {"textMessage": {"text": text}, "phoneNumbers": [number], "withDeliveryReport": True})
    data = response.json() if response.content else {}
    return data.get("id"), GATEWAY_STATES.get(data.get("state") or "", PENDING)


# --- Sending -----------------------------------------------------------------------------------------


def send_sms(
    phone: str,
    text: str,
    purpose: str,
    *,
    user_id: str | None = None,
    subscription_id: int | None = None,
    language: str | None = None,
) -> dict:
    """Send one text and save it in sms_messages. Returns the saved row (status: mocked, pending,
    sent or failed). `text` must already be final (see with_stop_line).
    A login code is sent as written but saved and logged with the code hidden ("******")."""
    cfg = settings()
    if sms_length(text) > SMS_LIMIT:
        raise ValueError("An SMS must be at most 160 characters: shorten it with with_stop_line()")
    now = clock.now()
    row = {
        "user_id": user_id,
        "subscription_id": subscription_id,
        "message": hide_code(text) if purpose == LOGIN_CODE else text,
        "language": sms_texts.language_code(language) if language else None,
        "purpose": purpose,
        "mode": cfg.mode,
        "tries": 1,
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }
    try:
        number = to_e164(phone)
    except InvalidPhone as problem:
        log.warning("SMS (%s) not sent: %s", purpose, problem)
        return sms_messages.add({**row, "phone_number": phone, "status": FAILED, "error": str(problem)})
    row["phone_number"] = number

    if cfg.mode == MOCK:
        log.info("Mock SMS (%s) to %s: %s", purpose, mask(number), row["message"])
        return sms_messages.add({**row, "status": MOCKED, "sent_at": now.isoformat()})

    saved = sms_messages.add({**row, "status": QUEUED})
    return _try_send(saved, cfg, text)


def hide_code(text: str) -> str:
    """"Your SAKA code is 048213" -> "Your SAKA code is ******" (for the saved copy and logs)."""
    return re.sub(r"\d{6}", "******", text)


def _try_send(row: dict, cfg: SmsSettings, text: str | None = None) -> dict:
    """One try (with its quick retries). On failure, the next 30-minute try is planned.
    `text` is the real text when the saved copy hides a code."""
    now = clock.now()
    try:
        gateway_id, status = _post_text(cfg, row["phone_number"], text or row["message"])
    except GatewayError as problem:
        fields = {"status": FAILED, "error": str(problem), "next_try_at": next_try(row, now), "updated_at": now.isoformat()}
        log.warning("SMS %s (%s) to %s failed, try %s: %s", row["sms_id"], row["purpose"], mask(row["phone_number"]), row["tries"], problem)
        return sms_messages.update(row["sms_id"], fields)
    log.info("SMS %s (%s) to %s taken by the gateway: %s", row["sms_id"], row["purpose"], mask(row["phone_number"]), gateway_id)
    fields = {
        "status": status,
        "gateway_message_id": gateway_id,
        "error": None,
        "next_try_at": None,
        "sent_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }
    return sms_messages.update(row["sms_id"], fields)


def next_try(row: dict, now: datetime) -> str | None:
    """30 minutes later, unless this was the 3rd try (or an admin test text)."""
    if row.get("purpose") in (TEST, LOGIN_CODE, STOP_REPLY) or (row.get("tries") or 1) >= MAX_TRIES:
        return None
    return (now + RETRY_EVERY).isoformat()


def send_many(texts: list[dict]) -> list[dict]:
    """Send several texts one at a time, SMS_SEND_DELAY_SECONDS apart (the gateway phone sends one by one).
    Each item has the send_sms arguments: phone, text, purpose, and optionally user_id, subscription_id, language."""
    cfg = settings()
    rows = []
    for index, item in enumerate(texts):
        if index and cfg.mode != MOCK and cfg.delay_seconds:
            time.sleep(cfg.delay_seconds)
        rows.append(send_sms(**item))
    return rows


def retry_due(now: datetime | None = None) -> list[dict]:
    """The 30-minute retries: every failed text whose next try is due is sent again (tries + 1)."""
    cfg = settings()
    now = now or clock.now()
    rows = []
    for index, row in enumerate(sms_messages.due_for_retry(now.isoformat())):
        if cfg.mode == MOCK:
            # Switched to mock after it failed: count it as sent, nothing is texted.
            rows.append(sms_messages.update(row["sms_id"], {"status": MOCKED, "next_try_at": None, "mode": MOCK, "updated_at": now.isoformat()}))
            continue
        if index and cfg.delay_seconds:
            time.sleep(cfg.delay_seconds)
        row = sms_messages.update(row["sms_id"], {"tries": (row.get("tries") or 1) + 1, "mode": cfg.mode, "updated_at": now.isoformat()})
        rows.append(_try_send(row, cfg))
    return rows


# --- State and health --------------------------------------------------------------------------------


def check_sms_status(gateway_message_id: str) -> dict | None:
    """Ask the gateway how a text is doing and save it in sms_messages. Returns the row
    (unchanged if the gateway cannot be asked right now), or None if no text has this id."""
    row = sms_messages.find_by_gateway_id(gateway_message_id)
    if row is None:
        return None
    cfg = settings()
    if row.get("mode") == MOCK or cfg.mode == MOCK or row["status"] in (DELIVERED, MOCKED):
        return row
    try:
        response = _request(cfg, "GET", f"/message/{gateway_message_id}")
    except GatewayError as problem:
        log.warning("Could not ask the SMS gateway about %s: %s", gateway_message_id, problem)
        return row
    data = response.json() if response.content else {}
    status = GATEWAY_STATES.get(data.get("state") or "", row["status"])
    if status == row["status"]:
        return row
    now = clock.now()
    fields = {"status": status, "updated_at": now.isoformat()}
    if status == FAILED:
        fields["error"] = "The gateway phone could not send the text."
        fields["next_try_at"] = next_try(row, now)
    return sms_messages.update(row["sms_id"], fields)


def gateway_health() -> dict:
    """For the admin screen. local: asks the phone's /health; cloud: only tells that cloud mode is used
    (the cloud server has no safe check; send a test SMS to be sure); mock: nothing to check."""
    cfg = settings()
    if cfg.mode == MOCK:
        return {"mode": MOCK, "ok": True, "detail": "Mock mode: texts are only logged, nothing is sent."}
    if not cfg.configured:
        return {"mode": cfg.mode, "ok": False, "detail": f"SMS_MODE={cfg.mode}, but its URL, user or password is missing in .env."}
    if cfg.mode == CLOUD:
        return {"mode": CLOUD, "ok": True, "detail": "Cloud mode (SMSGate cloud server). Send a test SMS to check it."}
    try:
        response = httpx.get(f"{cfg.url}/health", auth=(cfg.user, cfg.password), timeout=TIMEOUT_SECONDS)
    except httpx.TransportError:
        return {"mode": LOCAL, "ok": False, "detail": _connection_hint(cfg)}
    is_json = response.headers.get("content-type", "").startswith("application/json")
    data = response.json() if response.content and is_json else {}
    ok = response.status_code < 400 and data.get("status", "pass") == "pass"
    return {"mode": LOCAL, "ok": ok, "detail": f"Gateway phone answered: {data.get('status') or response.status_code}"}
