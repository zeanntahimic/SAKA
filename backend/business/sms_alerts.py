"""Alerts and Notifications Subsystem: SMS Alerts Subscription Function (UC10, Lucid page 46),
and the SMS copies of the other alerts (UC5, UC9, UC11, UC12).

Subscription:
  * subscribe at sign-up ("Send me SMS alerts", data/sms_subscriptions.py, all three types, no second
    code) or later in Settings > SMS Alerts, choosing the types (POST /sms/subscribe);
  * another number (e.g. a parent's phone, added 9 Dec 2026): POST /sms/other-number/send-code texts a
    code to it, POST /sms/other-number/verify turns it on (same limits as every code: 60 s between
    codes, 5 wrong tries lock for 15 minutes). The old subscription stays until the code is right;
  * choose the types later (PATCH /sms/types). Turning off all of them unsubscribes (the app asks first);
  * unsubscribe in Settings (is_active = false). Inactive subscribers never get texts;
  * the STOP reply (POST /sms/incoming, SMSGate's "sms:received" webhook): that number is
    unsubscribed, gets one confirmation text, and the account holder gets a push. It needs the backend
    on a public HTTPS address and SMS_WEBHOOK_TOKEN in .env (see the route).

SMS copies: each goes only to active subscribers who chose that type, in the subscriber's language,
at most 160 characters with the STOP line (services/sms.py):
  weather_alerts           storm alert (per crop advice), storm advisory (no planted crops), all-clear,
                           planting and harvest check results
  planting_season_updates  planting season starts (the season first, the weather advice after it)
  harvest_reminders        3 days before / on the harvest date, harvest date changed, auto-clear warning
A text that fails is tried again every 30 minutes, 3 tries in all; then the user gets a push and the
Alerts screen banner (run_sms_job, every 5 minutes from the Scheduler).

Admin tools: POST /admin/sms/test, GET /admin/sms/status/{sms_id}, GET /admin/sms/health.
"""

import logging
import secrets
import threading
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

import config
from access import ADMIN, FARMER, MASTER_ADMIN, CurrentUser, require
from business.notifications import notify
from data import notifications, sms_messages, sms_subscriptions, users
from services import clock, otp, push_texts, sms, sms_texts, weather_rules

log = logging.getLogger("saka.sms_alerts")

WEATHER, SEASON, HARVEST = "weather_alerts", "planting_season_updates", "harvest_reminders"
SMS_FAILURE = "sms failure"
DEMO_TAG = "[DEMO] "  # demo mode (business/demo.py)
ALERTS_SCREEN = "/farmer/home/alerts"
SMS_FAILED_MESSAGE = (
    "We couldn't text you this alert. Please check that your phone is on and has a signal, "
    "your inbox is not full, and your number is still active."
)
LOOK_BACK = timedelta(days=3)  # texts older than this are no longer followed up

router = APIRouter(prefix="/sms", tags=["sms"])
admin_router = APIRouter(prefix="/admin/sms", tags=["sms"])


# --- Sending copies ----------------------------------------------------------------------------------


def _send(subscriptions: dict[str, dict], purpose: str, body_for, prefix: str = "") -> int:
    """One text per subscriber, sent one at a time (SMS_SEND_DELAY_SECONDS apart).
    body_for(user_id, language) -> (body, fallback or None). prefix: "[DEMO] " in demo mode.
    A gateway problem never stops the push alerts that called this: it is logged instead."""
    texts = []
    for user_id, subscription in subscriptions.items():
        language = subscription.get("language")
        body, fallback = body_for(user_id, language)
        if prefix:
            body, fallback = prefix + body, prefix + (fallback or sms_texts.text(language, "tooLong"))
        texts.append(
            {
                "phone": subscription["phone_number"],
                "text": sms.with_stop_line(body, language, fallback),
                "purpose": purpose,
                "user_id": user_id,
                "subscription_id": subscription["subscription_id"],
                "language": language,
            }
        )
    try:
        return len(sms.send_many(texts))
    except Exception:  # noqa: BLE001  (the push alerts must still go out)
        log.exception("SMS copies (%s) could not be sent", purpose)
        return 0


def in_background(function, *args) -> None:
    """For copies made while a screen waits for an answer (weather checks, a crop edit):
    the texts are sent after the answer, so the farmer or admin does not wait for the gateway."""
    threading.Thread(target=function, args=args, daemon=True).start()


def _safe_subscribers(user_ids: list[str], sms_type: str, test_only: bool = False) -> dict[str, dict]:
    try:
        if test_only:
            return sms_subscriptions.active_for_users(user_ids, sms_type, test_only=True)
        return sms_subscriptions.active_for_users(user_ids, sms_type)
    except Exception:  # noqa: BLE001
        log.exception("Could not read SMS subscriptions")
        return {}


def storm_alert_copies(place: str, advice_by_user: dict[str, list[tuple[dict, str]]], prefix: str = "", test_only: bool = False) -> int:
    """Storm alert to subscribers with planted crops: "Pechay: harvest early if mature, Okra: protect your crop".
    advice_by_user: {user_id: [(crop, "Harvest early if mature" | "Protect your crop"), ...]}."""
    subscribers = _safe_subscribers(list(advice_by_user), WEATHER, test_only)

    def build(user_id, language):
        lines = []
        for crop, advice in advice_by_user[user_id]:
            key = "advice.harvestEarly" if advice == weather_rules.HARVEST_EARLY else "advice.protect"
            line = f"{sms_texts.crop_name(crop, language)}: {sms_texts.text(language, key)}"
            if line not in lines:
                lines.append(line)
        full = sms_texts.text(language, "stormAlert", place=place, advice=", ".join(lines))
        short = sms_texts.text(language, "stormAlert", place=place, advice=sms_texts.text(language, "stormAdviceShort"))
        return full, short

    return _send(subscribers, "storm alert", build, prefix)


def storm_advisory_copies(place: str, user_ids: list[str], prefix: str = "", test_only: bool = False) -> int:
    """Storm advisory to subscribers without planted crops (planting is not recommended for now)."""
    subscribers = _safe_subscribers(user_ids, WEATHER, test_only)
    return _send(subscribers, "storm advisory", lambda user_id, lang: (sms_texts.text(lang, "stormAdvisory", place=place), None), prefix)


def all_clear_copies(place: str, user_ids: list[str], prefix: str = "", test_only: bool = False) -> int:
    subscribers = _safe_subscribers(user_ids, WEATHER, test_only)
    return _send(subscribers, "all-clear", lambda user_id, lang: (sms_texts.text(lang, "allClear", place=place), None), prefix)


def season_copies(starting: list[dict], level: str, user_ids: list[str], prefix: str = "", test_only: bool = False) -> int:
    """Planting season starts for up to three crops, then the weather advice (Clear / Caution / Storm)."""

    def build(user_id, language):
        names = sms_texts.name_list([sms_texts.crop_name(crop, language) for crop in starting], language)
        advice = sms_texts.text(language, f"season.{level}")
        return sms_texts.text(language, "seasonAlert", crops=names, advice=advice), None

    return _send(_safe_subscribers(user_ids, SEASON, test_only), "season alert", build, prefix)


def harvest_reminder_text(crops_by_days: dict[int, list[dict]], today: date, language: str | None) -> str:
    """Today's crops are "ready to harvest today"; later ones say in how many days (never "harvest now")."""
    today_names = [sms_texts.crop_name(crop, language) for crop in crops_by_days.get(0, [])]
    later = {days: crops for days, crops in sorted(crops_by_days.items()) if days > 0}
    later_names = [sms_texts.crop_name(crop, language) for crops in later.values() for crop in crops]
    if not later:
        if len(today_names) == 1:
            return sms_texts.text(language, "harvestToday", crop=today_names[0])
        return sms_texts.text(language, "harvestMany", crops=sms_texts.name_list(today_names, language))
    if not today_names and len(later) == 1:
        days = next(iter(later))
        names = sms_texts.name_list(later_names, language)
        if days == 3:
            return sms_texts.text(language, "harvestIn3Days", crop=names)
        day = sms_texts.short_date(language, today + timedelta(days=days))
        return sms_texts.text(language, "harvestInDays", crop=names, days=days, date=day)
    return sms_texts.text(
        language,
        "harvestMixed",
        today=sms_texts.name_list(today_names, language),
        later=sms_texts.name_list(later_names, language),
    )


def harvest_reminder_copies(crops_by_user: dict[str, dict[int, list[dict]]], today: date) -> int:
    """The 6:00 AM harvest reminders: one text per subscriber for all of their crops."""
    subscribers = _safe_subscribers(list(crops_by_user), HARVEST)
    return _send(subscribers, "harvest reminder", lambda user_id, lang: (harvest_reminder_text(crops_by_user[user_id], today, lang), None))


def harvest_date_changed_copies(crop: dict, harvest_by_user: dict[str, date]) -> int:
    """An admin changed days_to_harvest: each owner hears the new harvest date (the latest one, if several)."""

    def build(user_id, language):
        day = sms_texts.short_date(language, harvest_by_user[user_id])
        return sms_texts.text(language, "harvestDateChanged", crop=sms_texts.crop_name(crop, language), date=day), None

    return _send(_safe_subscribers(list(harvest_by_user), HARVEST), "harvest date changed", build)


def auto_clear_warning_copies(entries: list[dict]) -> int:
    """23 days after the harvest date: "Did you harvest [crop]? It will be removed ... in 7 days"."""
    crops_by_user: dict[str, list[dict]] = {}
    for entry in entries:
        crops_by_user.setdefault(entry["user_id"], []).append(entry.get("crops") or {})
    subscribers = _safe_subscribers(list(crops_by_user), HARVEST)

    def build(user_id, language):
        names = sms_texts.name_list([sms_texts.crop_name(crop, language) for crop in crops_by_user[user_id]], language)
        return sms_texts.text(language, "autoClearWarning", crop=names), None

    return _send(subscribers, "auto-clear warning", build)


def planting_check_copy(user_id: str, crop: dict, result: str, demo: bool = False) -> int:
    """demo: the check used a simulated forecast, so the text says [DEMO] and goes only to a test subscriber."""
    def build(_user_id, language):
        body = sms_texts.text(
            language,
            "weatherCheck",
            check=sms_texts.text(language, "plantingCheck"),
            crop=sms_texts.crop_name(crop, language),
            result=sms_texts.text(language, f"result.{result}"),
        )
        return body, None

    return _send(_safe_subscribers([user_id], WEATHER, demo), "planting check", build, DEMO_TAG if demo else "")


def harvest_check_copy(user_id: str, entry: dict, crop: dict, result: str, demo: bool = False) -> int:
    """Uses the My Crops planting date and its estimated harvest date, so a far-off harvest is never "now"."""

    def build(_user_id, language):
        planted = sms_texts.short_date(language, date.fromisoformat(entry["planting_date"]))
        harvest = sms_texts.short_date(language, date.fromisoformat(entry["estimated_harvest_date"]))
        body = sms_texts.text(
            language,
            "harvestCheck",
            crop=sms_texts.crop_name(crop, language),
            planted=planted,
            result=sms_texts.text(language, f"result.{result}"),
            date=harvest,
        )
        return body, None

    return _send(_safe_subscribers([user_id], WEATHER, demo), "harvest check", build, DEMO_TAG if demo else "")


# --- Retries, states, and telling the user -----------------------------------------------------------


def run_sms_job() -> dict:
    """Every 5 minutes: ask the gateway about texts it took, send the 30-minute retries that are due,
    and tell users (push + Alerts banner) about texts that failed 3 times."""
    now = clock.now()
    since = (now - LOOK_BACK).isoformat()
    summary = {"states_checked": 0, "retried": 0, "users_told": 0}
    try:
        for row in sms_messages.waiting_for_state(since):
            sms.check_sms_status(row["gateway_message_id"])
            summary["states_checked"] += 1
        summary["retried"] = len(sms.retry_due(now))
        for row in sms_messages.given_up(since):
            if notifications.exists(row["user_id"], SMS_FAILURE, "sms_messages", row["sms_id"], since):
                continue
            notify(
                row["user_id"],
                notification_type=SMS_FAILURE,
                setting=None,  # about a text that was not delivered: always shown
                title="SMS not sent",
                message=SMS_FAILED_MESSAGE,
                open_target=ALERTS_SCREEN,
                source_type="sms_messages",
                source_id=row["sms_id"],
                ceb=push_texts.pair("smsFailed"),
            )
            summary["users_told"] += 1
    except Exception:  # noqa: BLE001  (try again at the next run)
        log.exception("SMS job stopped early")
    if any(summary.values()):
        log.info("SMS job: %s", summary)
    return summary


# --- Settings > SMS Alerts (subscribe / unsubscribe) -------------------------------------------------


class SmsTypes(BaseModel):
    weather_alerts: bool = True
    planting_season_updates: bool = True
    harvest_reminders: bool = True


def subscription_view(subscription: dict | None, user_id: str | None = None) -> dict:
    active = bool(subscription and subscription.get("is_active"))
    account_phone = (users.get(user_id) or {}).get("phone_number") if user_id else None
    waiting = sms_subscriptions.waiting_for_code(user_id) if user_id else None
    return {
        "subscribed": active,
        "phone_number": subscription.get("phone_number") if subscription else None,
        "account_number": account_phone,
        "types": {sms_type: bool(subscription.get(sms_type)) for sms_type in sms_subscriptions.SMS_TYPES} if active else None,
        "waiting_number": waiting.get("phone_number") if waiting else None,
    }


def sms_fail(code: str, status: int, message: str, **extra) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


def number_or_fail(raw: str) -> str:
    try:
        return sms.to_e164(raw)
    except sms.InvalidPhone:
        raise sms_fail("invalid_phone", 400, "Please enter a valid mobile number.")


def free_number_or_fail(phone: str, user_id: str) -> None:
    taken = sms_subscriptions.active_for_phone(phone)
    if taken and taken.get("user_id") != user_id:
        raise sms_fail("already_subscribed", 409, "This number is already subscribed.")


def no_types_chosen(types: SmsTypes) -> bool:
    return not any(types.model_dump().values())


@router.get("/subscription")
def view_subscription(user: CurrentUser = Depends(require(FARMER))):
    return subscription_view(sms_subscriptions.latest_for_user(user.user_id), user.user_id)


class SubscribeRequest(BaseModel):
    types: SmsTypes = Field(default_factory=SmsTypes)


@router.post("/subscribe")
def subscribe(body: SubscribeRequest | None = None, user: CurrentUser = Depends(require(FARMER))):
    """Subscribe the account's own number (no code: it was verified at log in). Free."""
    types = (body or SubscribeRequest()).types
    if no_types_chosen(types):
        raise sms_fail("no_sms_types", 400, "Please choose at least one kind of SMS alert.")
    phone = number_or_fail((users.get(user.user_id) or {}).get("phone_number") or "")
    free_number_or_fail(phone, user.user_id)
    saved = sms_subscriptions.subscribe(user.user_id, phone, sms_texts.language_code(user.language), user.psgc_code)
    if not all(types.model_dump().values()):
        saved = sms_subscriptions.update(saved["subscription_id"], types.model_dump())
    return subscription_view(saved, user.user_id)


class OtherNumberRequest(BaseModel):
    phone_number: str = Field(max_length=30)
    types: SmsTypes = Field(default_factory=SmsTypes)


@router.post("/other-number/send-code")
def send_other_number_code(body: OtherNumberRequest, user: CurrentUser = Depends(require(FARMER))):
    """Texts to another number: first a code to that number, to check it is right and reachable."""
    if no_types_chosen(body.types):
        raise sms_fail("no_sms_types", 400, "Please choose at least one kind of SMS alert.")
    phone = number_or_fail(body.phone_number)
    if phone == (users.get(user.user_id) or {}).get("phone_number"):
        return subscribe(SubscribeRequest(types=body.types), user)  # the account's own number needs no code
    free_number_or_fail(phone, user.user_id)

    waiting = sms_subscriptions.waiting_for_code(user.user_id)
    now = otp.now()
    if waiting:
        locked_until = otp.parse_time(waiting.get("locked_until"))
        if otp.is_locked(locked_until, now):
            raise sms_fail("locked", 423, "Too many wrong tries", locked_until=locked_until.isoformat())
        sent_at = otp.parse_time(waiting.get("code_sent_at"))
        if sent_at and otp.resend_wait_left(sent_at + otp.CODE_LIFETIME, now) > 0:
            raise sms_fail("resend_too_soon", 429, "Please wait before asking for a new code.")
    try:
        code = otp.text_code(phone, user.language, user.user_id)
    except otp.OtpError as error:
        raise sms_fail(error.code, error.status, error.message)
    fields = {
        "phone_number": phone,
        "language": sms_texts.language_code(user.language),
        "psgc_code": user.psgc_code,
        "verify_code": otp.code_hash(phone, code),
        "code_sent_at": now.isoformat(),
        **body.types.model_dump(),
    }
    if waiting:
        sms_subscriptions.update(waiting["subscription_id"], fields)
    else:
        sms_subscriptions.add({"user_id": user.user_id, "is_active": False, "wrong_code_tries": 0, **fields})
    return {"sent_to": phone, "resend_wait_seconds": otp.RESEND_WAIT_SECONDS}


class OtherNumberCode(BaseModel):
    code: str = Field(max_length=10)


@router.post("/other-number/verify")
def verify_other_number(body: OtherNumberCode, user: CurrentUser = Depends(require(FARMER))):
    """Right code: texts go to the other number from now on (the old subscription is turned off)."""
    waiting = sms_subscriptions.waiting_for_code(user.user_id)
    if waiting is None:
        raise sms_fail("no_code_sent", 404, "Please ask for a code first.")
    now = otp.now()
    locked_until = otp.parse_time(waiting.get("locked_until"))
    if otp.is_locked(locked_until, now):
        raise sms_fail("locked", 423, "Too many wrong tries", locked_until=locked_until.isoformat())
    sent_at = otp.parse_time(waiting.get("code_sent_at"))
    expires = sent_at + otp.CODE_LIFETIME if sent_at else None
    if not otp.is_right_code(waiting.get("verify_code"), expires, waiting["phone_number"], body.code, now):
        tries, locked_until = otp.after_wrong_try(waiting.get("wrong_code_tries") or 0, now)
        sms_subscriptions.update(waiting["subscription_id"], {
            "wrong_code_tries": tries, "locked_until": locked_until.isoformat() if locked_until else None})
        if locked_until:
            raise sms_fail("locked", 423, "Too many wrong tries", locked_until=locked_until.isoformat())
        raise sms_fail("wrong_code", 400, "Wrong or expired code.", tries_left=otp.MAX_WRONG_TRIES - tries)

    free_number_or_fail(waiting["phone_number"], user.user_id)
    sms_subscriptions.unsubscribe(user.user_id)
    saved = sms_subscriptions.update(waiting["subscription_id"], {
        "is_active": True, "subscribed_at": now.isoformat(), "verify_code": None,
        "code_sent_at": None, "wrong_code_tries": 0, "locked_until": None})
    return subscription_view(saved, user.user_id)


@router.patch("/types")
def choose_types(body: SmsTypes, user: CurrentUser = Depends(require(FARMER))):
    """Which alerts come by SMS. None at all = unsubscribe (the app asks first, CLAUDE.md "SMS")."""
    current = sms_subscriptions.latest_for_user(user.user_id)
    if not current or not current.get("is_active"):
        raise sms_fail("not_subscribed", 404, "You are not subscribed to SMS alerts.")
    if no_types_chosen(body):
        sms_subscriptions.unsubscribe(user.user_id)
        return subscription_view(sms_subscriptions.latest_for_user(user.user_id), user.user_id)
    return subscription_view(sms_subscriptions.update(current["subscription_id"], body.model_dump()), user.user_id)


@router.post("/unsubscribe", status_code=204)
def unsubscribe(user: CurrentUser = Depends(require(FARMER))):
    """No more texts to this number; push notifications stay."""
    sms_subscriptions.unsubscribe(user.user_id)


# --- STOP reply (UC10 "The Receiving Phone Replies STOP") -------------------------------------------

STOP_WORDS = {"STOP", "UNSUBSCRIBE", "HUNONG"}  # "hunong" = stop in Cebuano
STOPPED_PUSH = "SMS alerts to {phone} were stopped because STOP was sent from that phone. You can turn them on again in Settings > SMS Alerts."


def stop_reply(phone: str, message: str) -> bool:
    """A text came in. STOP from a subscribed number: unsubscribe it, text one confirmation (no STOP
    line), and tell the account holder by push. Returns True when a subscription was stopped."""
    if (message or "").strip().upper().rstrip(".!") not in STOP_WORDS:
        return False
    try:
        number = sms.to_e164(phone)
    except sms.InvalidPhone:
        return False
    subscription = sms_subscriptions.active_for_phone(number)
    if subscription is None:
        return False
    sms_subscriptions.update(subscription["subscription_id"], {"is_active": False})
    language = subscription.get("language")
    sms.send_sms(number, sms.to_gsm7(sms_texts.text(language, "stopped")), sms.STOP_REPLY,
                 user_id=subscription.get("user_id"), subscription_id=subscription["subscription_id"], language=language)
    if subscription.get("user_id"):
        notify(subscription["user_id"], notification_type="sms stopped", setting=None, title="SMS alerts stopped",
               message=STOPPED_PUSH.format(phone=number), open_target="/farmer/settings/sms",
               ceb=push_texts.pair("smsStopped", phone=number))
    log.info("SMS alerts to %s stopped by a STOP reply", sms.mask(number))
    return True


@router.post("/incoming", status_code=204)
def incoming_sms(payload: dict, token: str = ""):
    """SMSGate webhook for received texts (event "sms:received"). Register it once with SMSGate:
      POST https://api.sms-gate.app/3rdparty/v1/webhooks  (basic auth: SMS_CLOUD_USER / SMS_CLOUD_PASS)
      {"url": "https://<public backend address>/sms/incoming?token=<SMS_WEBHOOK_TOKEN>", "event": "sms:received"}
    The token (a long random text in .env) keeps strangers from stopping someone's alerts."""
    expected = config.SMS_WEBHOOK_TOKEN
    if not expected or not secrets.compare_digest(token, expected):
        raise HTTPException(status_code=403, detail={"code": "forbidden", "message": "Wrong token."})
    data = payload.get("payload") or payload
    stop_reply(str(data.get("phoneNumber") or data.get("phone_number") or ""), str(data.get("message") or ""))


# --- Admin tools ---------------------------------------------------------------------------------------


class TestSmsRequest(BaseModel):
    phone_number: str | None = Field(default=None, max_length=20)   # empty: the admin's own number
    user_id: str | None = Field(default=None, max_length=64)        # or an account picked from the list
    text: str | None = Field(default=None, max_length=sms.BODY_LIMIT)


def admin_view(row: dict) -> dict:
    """What the admin screen shows about one text (the number is partly hidden)."""
    return {
        "sms_id": row["sms_id"],
        "status": row["status"],
        "mode": row.get("mode"),
        "purpose": row.get("purpose"),
        "phone_number": sms.mask(row.get("phone_number")),
        "gateway_message_id": row.get("gateway_message_id"),
        "tries": row.get("tries"),
        "error": row.get("error"),
        "message": row.get("message"),
        "updated_at": row.get("updated_at"),
    }


@admin_router.post("/test")
def send_test_sms(body: TestSmsRequest, admin: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN))):
    """Send one test text (to the admin's own number unless another is given). Not retried."""
    if body.user_id:
        account = users.get(body.user_id)
        if account is None:
            raise HTTPException(status_code=404, detail={"code": "no_account", "message": "This account was not found."})
        phone = account.get("phone_number") or ""
    else:
        phone = body.phone_number or (users.get(admin.user_id) or {}).get("phone_number") or ""
    try:
        phone = sms.to_e164(phone)
    except sms.InvalidPhone:
        raise HTTPException(status_code=400, detail={"code": "invalid_phone", "message": "Please enter a valid mobile number."})
    language = admin.language
    text = sms.with_stop_line(body.text or sms_texts.text(language, "test"), language)
    row = sms.send_sms(phone, text, sms.TEST, user_id=admin.user_id, language=language)
    return admin_view(row)


@admin_router.get("/recipients")
def test_sms_recipients(admin: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN))):
    """Accounts the Test SMS screen can pick from (team decision 8 Dec 2026, docs/changes-from-labs.md C32).
    Numbers are partly hidden; the full number never leaves the backend."""
    return [
        {
            "user_id": row["user_id"],
            "phone_number": sms.mask(row.get("phone_number")),
            "role": row.get("role"),
            "name": " ".join(part for part in (row.get("first_name"), row.get("last_name")) if part) or None,
            "is_me": row["user_id"] == admin.user_id,
        }
        for row in users.newest_accounts()
    ]


@admin_router.get("/status/{sms_id}")
def test_sms_status(sms_id: int, admin: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN))):
    """The text's state now; asks the gateway first if it took the text."""
    row = sms_messages.get(sms_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "sms_not_found", "message": "No text with this number."})
    if row.get("gateway_message_id"):
        row = sms.check_sms_status(row["gateway_message_id"]) or row
    return admin_view(row)


@admin_router.get("/health")
def gateway_health(admin: CurrentUser = Depends(require(ADMIN, MASTER_ADMIN))):
    return sms.gateway_health()
