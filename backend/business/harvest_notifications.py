"""Alerts and Notifications Subsystem: Harvest Notifications Function (UC5, CLAUDE.md "My Crops").

  * Each My Crops entry gets two reminders (harvest_reminders): 3 days before and on the estimated
    harvest date, sent at 6:00 AM by the daily job (business/daily_jobs.py).
  * Several crops the same morning -> one combined notification per user.
  * Only users with harvest_reminders turned on; it also covers the auto-clear warning and removal.
  * Push messages are English for now. SMS copies (UC10) go to subscribers who chose harvest
    reminders, in their language (business/sms_alerts.py).

Reminders whose day was missed (backend switched off at 6 AM) are sent at the next run, with the
days worked out again from the real harvest date; reminders for a harvest date that already
passed are skipped.
"""

from datetime import date, timedelta

from business import sms_alerts
from business.notifications import notify
from data import harvest_reminders, notifications
from services import clock, push_texts

THREE_DAYS_BEFORE = "3 days before"
ON_THE_DATE = "on the date"
SENT, DROPPED, SKIPPED = "Sent", "Dropped", "Skipped"
SETTING = "harvest_reminders"
MY_CROPS_SCREEN = "/farmer/my-crops"
DAYS_BEFORE = 3
AUTO_CLEAR_NOTICE_DAYS = 7  # the warning comes 23 days after harvest, removal at 30


def reminder_rows(entry: dict, today: date) -> list[dict]:
    """The two reminders for an entry; days already past (or today, after 6 AM) are left out."""
    harvest = date.fromisoformat(entry["estimated_harvest_date"])
    rows = [
        {"entry_id": entry["entry_id"], "reminder_type": THREE_DAYS_BEFORE, "send_date": harvest - timedelta(days=DAYS_BEFORE)},
        {"entry_id": entry["entry_id"], "reminder_type": ON_THE_DATE, "send_date": harvest},
    ]
    return [{**row, "send_date": row["send_date"].isoformat()} for row in rows if row["send_date"] > today]


def schedule_for_entry(entry: dict, today: date) -> None:
    """Called when a crop is added to My Crops or its planting date changes."""
    harvest_reminders.replace_for_entry(entry["entry_id"], reminder_rows(entry, today))


def crop_name(entry: dict) -> str:
    return (entry.get("crops") or {}).get("name_english") or "Your crop"


def reminder_message(crops_by_days: dict[int, list[str]], today: date) -> str:
    """One message for all of a user's crops this morning.
    {0: ["Pechay"]} -> "Pechay is ready to harvest today."
    {3: ["Okra"]}   -> "Okra will be ready to harvest in 3 days (Dec 8)."
    several         -> "Ready to harvest today: Pechay, Okra. In 3 days (Dec 8): White corn."
    """
    groups = sorted(crops_by_days.items())
    if len(groups) == 1 and len(groups[0][1]) == 1:
        days, (name,) = groups[0]
        if days == 0:
            return f"{name} is ready to harvest today."
        return f"{name} will be ready to harvest in {days} days ({short_date(today + timedelta(days=days))})."
    parts = []
    for days, names in groups:
        label = "Ready to harvest today" if days == 0 else f"In {days} days ({short_date(today + timedelta(days=days))})"
        parts.append(f"{label}: {', '.join(names)}.")
    return " ".join(parts)


def reminder_message_ceb(crops_by_days: dict[int, list[dict]], today: date) -> str:
    """reminder_message() in Cebu-Bisaya, with the crops' Cebuano names."""
    groups = sorted(crops_by_days.items())
    if len(groups) == 1 and len(groups[0][1]) == 1:
        days, (crop,) = groups[0]
        if days == 0:
            return push_texts.text("harvest.today", crop=push_texts.name(crop))
        return push_texts.text("harvest.inDays", crop=push_texts.name(crop), days=days,
                               date=push_texts.short_date(today + timedelta(days=days)))
    parts = []
    for days, crops in groups:
        label = (push_texts.text("harvest.groupToday") if days == 0 else
                 push_texts.text("harvest.groupInDays", days=days, date=push_texts.short_date(today + timedelta(days=days))))
        parts.append(f"{label}: {', '.join(push_texts.name(crop) for crop in crops)}.")
    return " ".join(parts)


def short_date(day: date) -> str:
    return f"{day.strftime('%b')} {day.day}"


def send_harvest_reminders(today: date) -> int:
    """6:00 AM: send every reminder that is due. Returns how many notifications were sent."""
    due = harvest_reminders.due_on(today)
    per_user: dict[str, dict] = {}
    for reminder in due:
        entry = reminder.get("my_crops")
        if not entry:
            continue
        days_left = (date.fromisoformat(entry["estimated_harvest_date"]) - today).days
        if days_left < 0:
            harvest_reminders.set_status([reminder["reminder_id"]], SKIPPED)
            continue
        user = per_user.setdefault(entry["user_id"], {"by_days": {}, "crops": {}, "reminder_ids": [], "entries": set()})
        user["reminder_ids"].append(reminder["reminder_id"])
        # A missed "3 days before" and today's reminder for the same crop: name the crop once.
        if entry["entry_id"] not in user["entries"]:
            user["entries"].add(entry["entry_id"])
            user["by_days"].setdefault(days_left, []).append(crop_name(entry))
            user["crops"].setdefault(days_left, []).append(entry.get("crops") or {})

    sent = 0
    for user_id, user in per_user.items():
        saved = notify(
            user_id,
            notification_type="harvest reminder",
            setting=SETTING,
            title="Harvest reminder",
            message=reminder_message(user["by_days"], today),
            open_target=MY_CROPS_SCREEN,
            source_type="harvest_reminders",
            source_id=user["reminder_ids"][0],
            ceb=(push_texts.text("harvest.title"), reminder_message_ceb(user["crops"], today)),
        )
        harvest_reminders.set_status(user["reminder_ids"], SENT if saved else DROPPED)
        sent += 1 if saved else 0
    sms_alerts.harvest_reminder_copies({user_id: user["crops"] for user_id, user in per_user.items()}, today)
    return sent


def send_auto_clear_warnings(entries: list[dict]) -> int:
    """23 days after the harvest date: "Did you harvest [crop]? It will be removed from My Crops in 7 days"."""
    sent = 0
    warned = []
    start_of_today = clock.now().replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
    for entry in entries:
        # The job may run twice on one day (backend restarted): warn only once.
        if notifications.exists(entry["user_id"], "auto-clear warning", "my_crops", entry["entry_id"], start_of_today):
            continue
        warned.append(entry)
        saved = notify(
            entry["user_id"],
            notification_type="auto-clear warning",
            setting=SETTING,
            title="Did you harvest?",
            message=f"Did you harvest {crop_name(entry)}? It will be removed from My Crops in {AUTO_CLEAR_NOTICE_DAYS} days",
            open_target=MY_CROPS_SCREEN,
            source_type="my_crops",
            source_id=entry["entry_id"],
            ceb=push_texts.pair("autoClear", crop=push_texts.name(entry.get("crops")), days=AUTO_CLEAR_NOTICE_DAYS),
        )
        sent += 1 if saved else 0
    sms_alerts.auto_clear_warning_copies(warned)
    return sent


def send_auto_cleared(entries: list[dict]) -> int:
    """The entry was removed because nobody answered the warning."""
    sent = 0
    for entry in entries:
        saved = notify(
            entry["user_id"],
            notification_type="auto-cleared",
            setting=SETTING,
            title="Removed from My Crops",
            message=f"{crop_name(entry)} was removed from My Crops.",
            open_target=MY_CROPS_SCREEN,
            source_type="my_crops",
            source_id=entry["entry_id"],
            ceb=push_texts.pair("autoCleared", crop=push_texts.name(entry.get("crops"))),
        )
        sent += 1 if saved else 0
    return sent
