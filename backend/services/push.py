"""Infrastructure Services: Push Notification Service (Expo push service, CLAUDE.md section 3).

Sends a push to every phone (Expo push token) a user has. No key is needed by default; if the team
turns on "enhanced push security" in the Expo dashboard, put EXPO_ACCESS_TOKEN in backend/.env.

Expo Go on Android cannot receive push (Expo SDK 53+), so until the team makes a development build
no phone has a token and this sends nothing. The notification is still saved in the notifications
table and shown in the app's Alerts screen.
"""

import logging
import os

import httpx

from data import push_tokens

log = logging.getLogger("saka.push")

EXPO_PUSH_URL = "https://exp.host/--/api/v2/push/send"
ANDROID_CHANNEL = "default"


def send(user_id: str, title: str, body: str, open_target: str | None = None) -> int:
    """Push to all of the user's phones. Returns how many phones Expo accepted. Never raises."""
    try:
        tokens = push_tokens.for_user(user_id)
    except Exception:
        log.exception("Could not read push tokens")
        return 0
    if not tokens:
        return 0

    messages = [
        {
            "to": token,
            "title": title,
            "body": body,
            "sound": "default",
            "channelId": ANDROID_CHANNEL,
            # The app opens this screen when the notification is tapped.
            "data": {"open_target": open_target} if open_target else {},
        }
        for token in tokens
    ]
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if os.getenv("EXPO_ACCESS_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['EXPO_ACCESS_TOKEN']}"

    try:
        response = httpx.post(EXPO_PUSH_URL, json=messages, headers=headers, timeout=15)
        response.raise_for_status()
        tickets = response.json().get("data", [])
    except Exception:
        log.exception("Expo push failed")
        return 0

    accepted = 0
    for token, ticket in zip(tokens, tickets):
        if ticket.get("status") == "ok":
            accepted += 1
        elif (ticket.get("details") or {}).get("error") == "DeviceNotRegistered":
            push_tokens.remove(token)  # the app was removed from that phone
        else:
            log.warning("Expo push ticket error: %s", ticket.get("message"))
    return accepted
