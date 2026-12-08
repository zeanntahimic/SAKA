"""Harvest Notification (UC5): reminder dates, one combined message per user, settings, and the daily run."""

from datetime import date, datetime

import pytest

from business import daily_jobs, harvest_notifications as hn, my_crops as my_crops_business
from data import harvest_reminders, my_crops, notification_settings, notifications, usage_events
from services import clock, push

TODAY = date(2026, 12, 5)


def reminder(reminder_id, user, entry_id, harvest, name, kind="on the date"):
    return {
        "reminder_id": reminder_id,
        "reminder_type": kind,
        "my_crops": {"entry_id": entry_id, "user_id": user, "estimated_harvest_date": harvest, "crops": {"name_english": name}},
    }


class Fakes:
    def __init__(self, monkeypatch):
        self.due, self.saved, self.pushed, self.statuses = [], [], [], {}
        self.turned_off: set[str] = set()
        monkeypatch.setattr(clock, "now", lambda: datetime(2026, 12, 5, 6, 0, tzinfo=clock.MANILA))
        monkeypatch.setattr(harvest_reminders, "due_on", lambda day: self.due)
        monkeypatch.setattr(harvest_reminders, "set_status", lambda ids, status: self.statuses.update({i: status for i in ids}))
        monkeypatch.setattr(notification_settings, "is_on", lambda user, setting: user not in self.turned_off)
        monkeypatch.setattr(notifications, "add", lambda row: self.saved.append(row) or row)
        monkeypatch.setattr(
            notifications,
            "exists",
            lambda user, kind, source_type, source_id, after: any(
                row["user_id"] == user and row["notification_type"] == kind and row["source_id"] == source_id for row in self.saved
            ),
        )
        monkeypatch.setattr(push, "send", lambda user, title, body, target=None: self.pushed.append((user, title, body)) or 0)


@pytest.fixture
def fakes(monkeypatch):
    return Fakes(monkeypatch)


# --- reminder dates --------------------------------------------------------------------------


def test_two_reminders_three_days_before_and_on_the_date():
    rows = hn.reminder_rows({"entry_id": 1, "estimated_harvest_date": "2026-12-20"}, TODAY)
    assert [(row["reminder_type"], row["send_date"]) for row in rows] == [("3 days before", "2026-12-17"), ("on the date", "2026-12-20")]


def test_past_reminder_days_are_not_scheduled():
    assert hn.reminder_rows({"entry_id": 1, "estimated_harvest_date": "2026-12-04"}, TODAY) == []


# --- messages ----------------------------------------------------------------------------------


def test_single_crop_messages():
    assert hn.reminder_message({0: ["Pechay"]}, TODAY) == "Pechay is ready to harvest today."
    assert hn.reminder_message({3: ["Okra"]}, TODAY) == "Okra will be ready to harvest in 3 days (Dec 8)."


def test_several_crops_make_one_message():
    message = hn.reminder_message({3: ["White corn"], 0: ["Pechay", "Okra"]}, TODAY)
    assert message == "Ready to harvest today: Pechay, Okra. In 3 days (Dec 8): White corn."


# --- sending -----------------------------------------------------------------------------------


def test_one_notification_per_user_and_reminders_marked_sent(fakes):
    fakes.due = [
        reminder(1, "jose", 10, "2026-12-05", "Pechay"),
        reminder(2, "jose", 11, "2026-12-08", "Okra", "3 days before"),
        reminder(3, "maria", 12, "2026-12-05", "Eggplant"),
    ]
    assert hn.send_harvest_reminders(TODAY) == 2
    jose = next(row for row in fakes.saved if row["user_id"] == "jose")
    assert jose["message"] == "Ready to harvest today: Pechay. In 3 days (Dec 8): Okra."
    assert jose["notification_type"] == "harvest reminder" and jose["status"] == "Sent"
    assert jose["open_target"] == "/farmer/my-crops"
    assert len(fakes.pushed) == 2
    assert fakes.statuses == {1: "Sent", 2: "Sent", 3: "Sent"}


def test_turned_off_reminders_are_dropped(fakes):
    fakes.turned_off.add("jose")
    fakes.due = [reminder(1, "jose", 10, "2026-12-05", "Pechay")]
    assert hn.send_harvest_reminders(TODAY) == 0
    assert fakes.saved == [] and fakes.pushed == []
    assert fakes.statuses == {1: "Dropped"}


def test_missed_reminder_uses_the_real_days_left_and_names_the_crop_once(fakes):
    # The backend was off on 2 Dec; today both reminders of the same crop are due.
    fakes.due = [
        reminder(1, "jose", 10, "2026-12-05", "Pechay", "3 days before"),
        reminder(2, "jose", 10, "2026-12-05", "Pechay"),
    ]
    hn.send_harvest_reminders(TODAY)
    assert [row["message"] for row in fakes.saved] == ["Pechay is ready to harvest today."]


def test_reminder_after_the_harvest_date_is_skipped(fakes):
    fakes.due = [reminder(1, "jose", 10, "2026-12-01", "Pechay")]
    assert hn.send_harvest_reminders(TODAY) == 0
    assert fakes.statuses == {1: "Skipped"}


def test_auto_clear_warning_text_and_sent_only_once_a_day(fakes):
    entry = {"entry_id": 10, "user_id": "jose", "crops": {"name_english": "Pechay"}}
    assert hn.send_auto_clear_warnings([entry]) == 1
    assert hn.send_auto_clear_warnings([entry]) == 0
    assert fakes.saved[0]["message"] == "Did you harvest Pechay? It will be removed from My Crops in 7 days"


def test_daily_run_does_all_jobs(fakes, monkeypatch):
    fakes.due = [reminder(1, "jose", 10, "2026-12-05", "Pechay")]
    monkeypatch.setattr(my_crops, "harvest_on", lambda day: [{"entry_id": 20, "user_id": "jose", "crops": {"name_english": "Okra"}}])
    monkeypatch.setattr(
        my_crops,
        "due_for_auto_clear",
        lambda day: [{"entry_id": 30, "user_id": "maria", "crop_id": 1, "users": {"psgc_code": "x"}, "crops": {"name_english": "White corn"}}],
    )
    monkeypatch.setattr(my_crops, "delete", lambda entry_id: None)
    monkeypatch.setattr(usage_events, "add", lambda **event: None)
    monkeypatch.setattr(daily_jobs.season_check, "update_season_periods", lambda day: 0)
    monkeypatch.setattr(daily_jobs.statistics, "update_daily_totals", lambda day: 0)
    assert daily_jobs.run(TODAY) == {
        "harvest_reminders": 1, "auto_clear_warnings": 1, "auto_cleared": 1, "season_alerts": 0, "season_periods_added": 0,
        "usage_totals_saved": 0,
    }
    assert [row["notification_type"] for row in fakes.saved] == ["harvest reminder", "auto-clear warning", "auto-cleared"]
    assert fakes.saved[-1]["message"] == "White corn was removed from My Crops."
    assert my_crops_business.WARNING_DAYS_AFTER_HARVEST == 23
