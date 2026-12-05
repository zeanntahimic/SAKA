"""My Crops (UC4): harvest date math, the planting date check, auto-clear dates, and owner checks."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from business import my_crops as mc
from data import app_config, crops, harvest_reminders, my_crops, usage_events
from services import clock

TODAY = date(2026, 12, 5)
FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0702211000", language="English")
PECHAY = {"crop_id": 4, "days_to_harvest": 35, "is_hidden": False}


# --- harvest date math --------------------------------------------------------------


def test_harvest_date_is_planting_date_plus_days_to_harvest():
    dates = mc.harvest_dates(date(2026, 11, 1), 35, 0.15)
    assert dates["estimated_harvest_date"] == "2026-12-06"


def test_early_harvest_window_is_the_last_15_percent():
    # 35 days x 15% = 5.25 -> 6 whole days, so the window starts on day 29.
    dates = mc.harvest_dates(date(2026, 11, 1), 35, 0.15)
    assert dates["early_harvest_start"] == "2026-11-30"
    # 100 days x 15% = exactly 15 days -> starts on day 85.
    assert mc.harvest_dates(date(2026, 1, 1), 100, 0.15)["early_harvest_start"] == "2026-03-27"


def test_auto_clear_warning_and_removal_dates():
    dates = mc.harvest_dates(date(2026, 11, 1), 35, 0.15)  # harvest 6 Dec 2026
    assert mc.warning_date(date(2026, 12, 6)) == date(2026, 12, 29)  # 23 days after
    assert dates["auto_clear_date"] == "2027-01-05"  # 30 days after: 7 days after the warning


def test_planting_date_cannot_be_empty_or_in_the_future():
    assert mc.check_planting_date(TODAY, TODAY) == TODAY
    for bad in (None, date(2026, 12, 6)):
        with pytest.raises(Exception) as error:
            mc.check_planting_date(bad, TODAY)
        assert error.value.detail["message"] == "Please enter a valid planting date"


# --- the routes, with the database replaced by small fakes --------------------------


class FakeDb:
    def __init__(self, monkeypatch):
        self.entries: dict[int, dict] = {}
        self.events: list[dict] = []
        self.next_id = 1
        monkeypatch.setattr(clock, "today", lambda: TODAY)
        monkeypatch.setattr(app_config, "get_number", lambda key: 0.15)
        monkeypatch.setattr(crops, "get", lambda crop_id: PECHAY if crop_id == 4 else None)
        monkeypatch.setattr(my_crops, "add", self.add)
        monkeypatch.setattr(my_crops, "get", lambda entry_id: self.entries.get(entry_id))
        monkeypatch.setattr(my_crops, "update", self.update)
        monkeypatch.setattr(my_crops, "delete", lambda entry_id: self.entries.pop(entry_id))
        monkeypatch.setattr(usage_events, "add", lambda **event: self.events.append(event))
        self.reminders: dict[int, list] = {}
        monkeypatch.setattr(harvest_reminders, "replace_for_entry", lambda entry_id, rows: self.reminders.__setitem__(entry_id, rows))

    def add(self, entry):
        entry = {**entry, "entry_id": self.next_id}
        self.entries[self.next_id] = entry
        self.next_id += 1
        return entry

    def update(self, entry_id, fields):
        self.entries[entry_id].update(fields)
        return self.entries[entry_id]


@pytest.fixture
def db(monkeypatch):
    main.app.dependency_overrides[get_current_user] = lambda: FARMER
    yield FakeDb(monkeypatch)
    main.app.dependency_overrides.clear()


client = TestClient(main.app)


def test_add_saves_the_dates_and_counts_the_event(db):
    response = client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-12-01", "available_offline": True})
    assert response.status_code == 200
    body = response.json()
    assert body["already_ready"] is False
    entry = body["entry"]
    assert entry["estimated_harvest_date"] == "2027-01-05"
    assert entry["status"] == "Growing" and entry["user_id"] == "farmer-1" and entry["available_offline"] is True
    assert db.events == [{"event_type": "add to My Crops", "crop_id": 4, "psgc_code": "0702211000", "search_text": None}]


def test_same_crop_can_be_added_twice(db):
    client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-12-01"})
    client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-12-03"})
    assert len(db.entries) == 2


def test_future_or_missing_date_is_refused(db):
    for body in ({"crop_id": 4, "planting_date": "2026-12-06"}, {"crop_id": 4}):
        response = client.post("/my-crops", json=body)
        assert response.status_code == 400
        assert response.json()["detail"]["message"] == "Please enter a valid planting date"
    assert db.entries == {}


def test_old_planting_date_says_it_should_already_be_ready(db):
    body = client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-10-01"}).json()
    assert body["already_ready"] is True
    assert body["message"] == "This crop should already be ready to harvest."


def test_hidden_or_unknown_crop_cannot_be_added(db):
    assert client.post("/my-crops", json={"crop_id": 99, "planting_date": "2026-12-01"}).status_code == 404


def test_edit_date_works_out_every_date_again(db):
    entry = client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-12-01"}).json()["entry"]
    response = client.patch(f"/my-crops/{entry['entry_id']}", json={"planting_date": "2026-11-21"})
    assert response.json()["entry"]["estimated_harvest_date"] == "2026-12-26"
    assert response.json()["entry"]["auto_clear_date"] == "2027-01-25"


def test_harvested_and_removed_are_counted_separately(db):
    first = client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-12-01"}).json()["entry"]
    second = client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-12-01"}).json()["entry"]
    assert client.post(f"/my-crops/{first['entry_id']}/harvested").status_code == 204
    assert client.delete(f"/my-crops/{second['entry_id']}").status_code == 204
    assert db.entries == {}
    assert [event["event_type"] for event in db.events][-2:] == ["harvested", "removed"]


def test_a_farmer_cannot_change_someone_elses_crop(db):
    db.entries[50] = {"entry_id": 50, "user_id": "someone-else", "crop_id": 4, "estimated_harvest_date": "2026-11-01"}
    assert client.delete("/my-crops/50").status_code == 404
    assert client.post("/my-crops/50/harvested").status_code == 404
    assert 50 in db.entries


def test_keep_tracking_moves_auto_clear_to_30_days_from_today(db):
    # Harvest date 1 Nov 2026 -> warning on 24 Nov; today (5 Dec) is after the warning.
    db.entries[7] = {"entry_id": 7, "user_id": "farmer-1", "crop_id": 4, "estimated_harvest_date": "2026-11-01"}
    entry = client.post("/my-crops/7/keep-tracking").json()["entry"]
    assert entry["auto_clear_date"] == "2027-01-04"
    assert entry["status"] == "Keeping Track"


def test_keep_tracking_before_the_warning_is_refused(db):
    db.entries[8] = {"entry_id": 8, "user_id": "farmer-1", "crop_id": 4, "estimated_harvest_date": "2026-12-01"}
    assert client.post("/my-crops/8/keep-tracking").status_code == 400


def test_auto_clear_removes_due_entries_and_counts_them(monkeypatch):
    removed, events = [], []
    due = [{"entry_id": 3, "user_id": "u", "crop_id": 1, "users": {"psgc_code": "0730600000"}}]
    monkeypatch.setattr(my_crops, "due_for_auto_clear", lambda today: due)
    monkeypatch.setattr(my_crops, "delete", removed.append)
    monkeypatch.setattr(usage_events, "add", lambda **event: events.append(event))
    assert mc.auto_clear(TODAY) == due
    assert removed == [3]
    assert events == [{"event_type": "auto-cleared", "crop_id": 1, "psgc_code": "0730600000", "search_text": None}]


def test_warning_goes_to_entries_harvested_23_days_ago(monkeypatch):
    asked = []
    monkeypatch.setattr(my_crops, "harvest_on", lambda day: asked.append(day) or [])
    mc.entries_to_warn(TODAY)
    assert asked == [date(2026, 11, 12)]


def test_adding_schedules_the_two_harvest_reminders(db):
    entry = client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-12-01"}).json()["entry"]  # harvest 5 Jan
    assert [(row["reminder_type"], row["send_date"]) for row in db.reminders[entry["entry_id"]]] == [
        ("3 days before", "2027-01-02"),
        ("on the date", "2027-01-05"),
    ]


def test_editing_the_date_moves_the_reminders_and_skips_past_days(db):
    entry = client.post("/my-crops", json={"crop_id": 4, "planting_date": "2026-12-01"}).json()["entry"]
    client.patch(f"/my-crops/{entry['entry_id']}", json={"planting_date": "2026-11-02"})  # harvest 7 Dec 2026
    # "3 days before" (4 Dec) has passed, so only the harvest-day reminder is kept.
    assert db.reminders[entry["entry_id"]] == [{"entry_id": entry["entry_id"], "reminder_type": "on the date", "send_date": "2026-12-07"}]
