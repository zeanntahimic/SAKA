"""Alerts and Notifications Subsystem: shared notification steps (Lucid "Notification" states).

Creating -> Dropped (the user turned that type off) / Sent (saved in `notifications`, pushed to the phones).
Every feature that notifies a user goes through `notify()`.
Language (added 9 Dec 2026): a sender may also pass the Cebuano title and message (`ceb=`,
services/push_texts.py); users whose language is Cebu-Bisaya get those, everyone else the English.

Routes: the app registers or removes this phone's Expo push token.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from access import CurrentUser, get_current_user
from data import notification_settings, notifications, push_tokens, users
from services import clock, push, sms_texts

router = APIRouter(prefix="/notifications", tags=["notifications"])

SENT = "Sent"


def notify(
    user_id: str,
    notification_type: str,
    setting: str | None,
    title: str,
    message: str,
    open_target: str | None = None,
    source_type: str | None = None,
    source_id: int | None = None,
    ceb: tuple[str, str] | None = None,
) -> dict | None:
    """Save and push one notification. Returns None when the user turned this type off (Dropped).
    setting=None: always sent (Master Admin notifications cannot be turned off).
    ceb: (title, message) in Cebu-Bisaya, used when that is the user's language."""
    if setting is not None and not notification_settings.is_on(user_id, setting):
        return None
    if ceb is not None and sms_texts.language_code(user_language(user_id)) == sms_texts.CEB:
        title, message = ceb
    saved = notifications.add(
        {
            "user_id": user_id,
            "notification_type": notification_type,
            "message": message,
            "send_time": clock.now().isoformat(),
            "status": SENT,
            "open_target": open_target,
            "source_type": source_type,
            "source_id": source_id,
        }
    )
    push.send(user_id, title, message, open_target)
    return saved


def user_language(user_id: str) -> str | None:
    """The account's language ('English' / 'Cebu-Bisaya'); English if it cannot be read."""
    try:
        return (users.get(user_id) or {}).get("language")
    except Exception:  # noqa: BLE001  (a notification must still go out)
        return None


class PushTokenRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)


@router.post("/push-token", status_code=204)
def register_push_token(body: PushTokenRequest, user: CurrentUser = Depends(get_current_user)):
    """The app sends this phone's Expo push token after log in."""
    push_tokens.save(user.user_id, body.token)


@router.delete("/push-token", status_code=204)
def remove_push_token(body: PushTokenRequest, user: CurrentUser = Depends(get_current_user)):
    """Log out: this phone stops getting this user's notifications."""
    push_tokens.remove(body.token, user.user_id)
