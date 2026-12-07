"""Suggest a Crop (UC7): checks, one request per crop name, reject, approve through "Approve and add"."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from business import crops as crops_business
from business import notifications as notifications_business
from business import suggestions as suggestions_business
from data import change_log, crop_suggestions, crops, users
from services import clock

FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0730600000", language="English")
FARMER_2 = CurrentUser(user_id="farmer-2", role="farmer", admin_status=None, psgc_code="0730600000", language="English")
ADMIN = CurrentUser(user_id="admin-1", role="admin", admin_status="Active", psgc_code="0730600000", language="English")
PENDING_ADMIN = CurrentUser(user_id="admin-2", role="admin", admin_status="Pending", psgc_code=None, language="English")

TOMATO = {"crop_id": 1, "name_english": "Tomato", "name_filipino": "Kamatis", "name_cebuano": "Kamatis",
          "local_names": ["Tamatis"], "is_hidden": False}
OKRA = {"crop_id": 2, "name_english": "Okra", "name_filipino": "Okra", "name_cebuano": "Okra",
        "local_names": [], "is_hidden": True}
NEW_CROP = {
    "name_english": "Pigeon pea", "name_filipino": "Kadyos", "name_cebuano": "Kadyos", "local_names": [],
    "crop_type": "Vegetables", "best_season": "Dry", "planting_season_start": 11, "days_to_harvest": 120,
}


class Fakes:
    def __init__(self, monkeypatch):
        self.rows: dict[int, dict] = {}
        self.crops = [dict(TOMATO), dict(OKRA)]
        self.notified: list[tuple] = []
        self.added_crops: list[dict] = []
        self.minute = 0
        monkeypatch.setattr(clock, "now", self.now)
        monkeypatch.setattr(crops, "names", lambda: self.crops)
        monkeypatch.setattr(crops, "add", self.add_crop)
        monkeypatch.setattr(change_log, "add", lambda row: row)
        monkeypatch.setattr(users, "active_admin_ids", lambda: ["admin-1", "admin-3"])
        monkeypatch.setattr(users, "ids_for_farmer_features", lambda: ["farmer-1", "farmer-2", "farmer-3"])
        monkeypatch.setattr(users, "display_name", lambda user_id: "Ana Cruz")
        monkeypatch.setattr(crop_suggestions, "add", self.add)
        monkeypatch.setattr(crop_suggestions, "all_rows", lambda: [dict(row) for row in self.rows.values()])
        monkeypatch.setattr(crop_suggestions, "get", lambda i: dict(self.rows[i]) if i in self.rows else None)
        monkeypatch.setattr(crop_suggestions, "get_many", lambda ids: [dict(self.rows[i]) for i in ids if i in self.rows])
        monkeypatch.setattr(crop_suggestions, "update_many", lambda ids, fields: [self.rows[i].update(fields) for i in ids])
        monkeypatch.setattr(crop_suggestions, "delete", lambda i: self.rows.pop(i))
        record = lambda user_id, kind, setting, title, message, **extra: self.notified.append((user_id, kind, message, extra)) or {}
        # Each module imported notify by name, so replace it in each.
        for module in (notifications_business, crops_business, suggestions_business):
            monkeypatch.setattr(module, "notify", record)

    def now(self):
        self.minute += 1  # every suggestion a minute later than the one before
        return datetime(2026, 12, 8, 9, 0) + timedelta(minutes=self.minute)

    def add_crop(self, row):
        self.added_crops.append(row)
        return {**row, "crop_id": 9, "last_updated": "2026-12-08T01:00:00+00:00"}

    def add(self, row):
        row = {"suggestion_id": len(self.rows) + 1, "rejection_reason": None, "reviewed_by": None, "crop_id": None, **row}
        self.rows[row["suggestion_id"]] = row
        return row

    def kinds(self, kind):
        return [note for note in self.notified if note[1] == kind]


@pytest.fixture
def fakes(monkeypatch):
    yield Fakes(monkeypatch)
    main.app.dependency_overrides.clear()


client = TestClient(main.app)


def as_user(user):
    main.app.dependency_overrides[get_current_user] = lambda: user


def suggest(user, crop_name, notes=None):
    as_user(user)
    return client.post("/suggestions", json={"crop_name": crop_name, "notes": notes})


# --- farmer suggests ----------------------------------------------------------------------------


def test_farmer_suggests_a_new_crop(fakes):
    response = suggest(FARMER, "  Kadyos ", "Good for dry season")
    assert response.status_code == 200
    row = fakes.rows[1]
    assert (row["crop_name"], row["notes"], row["status"], row["farmer_id"]) == ("Kadyos", "Good for dry season", "Pending", "farmer-1")


def test_crop_name_is_required(fakes):
    response = suggest(FARMER, "   ")
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "name_required"
    assert fakes.rows == {}


@pytest.mark.parametrize("name", ["tomato", "KAMATIS", "Tamatis"])  # English, Filipino/Cebuano, local name
def test_crop_already_in_saka_is_shown(fakes, name):
    response = suggest(FARMER, name)
    assert response.status_code == 409
    assert response.json()["detail"] == {"code": "crop_exists", "message": "This crop is already in SAKA.", "crop_id": 1}
    assert fakes.rows == {}


def test_hidden_crop_is_not_available_right_now(fakes):
    detail = suggest(FARMER, "okra").json()["detail"]
    assert (detail["code"], detail["crop_id"]) == ("crop_hidden", 2)


def test_same_farmer_cannot_suggest_the_same_crop_twice(fakes):
    suggest(FARMER, "Kadyos")
    response = suggest(FARMER, "kadyos")
    assert response.status_code == 409
    assert response.json()["detail"]["message"] == "This crop has already been suggested."
    assert len(fakes.rows) == 1


def test_another_farmer_adds_to_the_same_request(fakes):
    suggest(FARMER, "Kadyos")
    assert suggest(FARMER_2, "KADYOS").status_code == 200
    as_user(ADMIN)
    pending = client.get("/suggestions/requests").json()["pending"]
    assert len(pending) == 1
    assert (pending[0]["crop_name"], pending[0]["farmers"], pending[0]["suggestion_ids"]) == ("Kadyos", 2, [1, 2])


def test_only_the_first_suggestion_tells_the_admins(fakes):
    suggest(FARMER, "Kadyos")
    suggest(FARMER_2, "Kadyos")
    told = fakes.kinds("new suggestion")
    assert sorted(note[0] for note in told) == ["admin-1", "admin-3"]


def test_guest_cannot_suggest(fakes):
    main.app.dependency_overrides.clear()
    assert client.post("/suggestions", json={"crop_name": "Kadyos"}).status_code == 401


# --- admin reviews ------------------------------------------------------------------------------


@pytest.mark.parametrize("user", [FARMER, PENDING_ADMIN])
def test_only_active_admins_see_requests(fakes, user):
    as_user(user)
    assert client.get("/suggestions/requests").status_code == 403


def test_reject_tells_every_farmer_with_the_reason(fakes):
    suggest(FARMER, "Rambutan")
    suggest(FARMER_2, "rambutan")
    as_user(ADMIN)
    response = client.post("/suggestions/reject", json={"suggestion_ids": [1, 2], "reason": "Not suited to Cebu's lowland climate."})
    assert response.status_code == 200
    assert all(row["status"] == "Rejected" and row["reviewed_by"] == "admin-1" for row in fakes.rows.values())
    results = fakes.kinds("suggestion result")
    assert sorted(note[0] for note in results) == ["farmer-1", "farmer-2"]
    assert results[0][2] == "Your suggested crop Rambutan was not approved. Reason: Not suited to Cebu's lowland climate."
    requests = client.get("/suggestions/requests").json()
    assert requests["pending"] == [] and requests["reviewed"][0]["status"] == "Rejected"


def test_request_reviewed_twice_is_refused(fakes):
    suggest(FARMER, "Rambutan")
    as_user(ADMIN)
    client.post("/suggestions/reject", json={"suggestion_ids": [1]})
    response = client.post("/suggestions/reject", json={"suggestion_ids": [1]})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "already_reviewed"


def test_farmer_notes_a_rejection_and_it_is_deleted(fakes):
    suggest(FARMER, "Rambutan")
    as_user(ADMIN)
    client.post("/suggestions/reject", json={"suggestion_ids": [1]})
    as_user(FARMER_2)
    assert client.post("/suggestions/1/acknowledge").status_code == 404  # not their suggestion
    as_user(FARMER)
    assert client.post("/suggestions/1/acknowledge").status_code == 204
    assert fakes.rows == {}


def test_pending_suggestion_cannot_be_acknowledged(fakes):
    suggest(FARMER, "Kadyos")
    assert client.post("/suggestions/1/acknowledge").status_code == 404
    assert 1 in fakes.rows


# --- approve and add ----------------------------------------------------------------------------


def test_approve_and_add_approves_when_the_crop_is_saved(fakes):
    suggest(FARMER, "Kadyos")
    suggest(FARMER_2, "Kadyos")
    as_user(ADMIN)
    response = client.post("/crops", json={**NEW_CROP, "suggestion_ids": [1, 2]})
    assert response.status_code == 200
    assert all(row["status"] == "Approved" and row["crop_id"] == 9 for row in fakes.rows.values())
    results = fakes.kinds("suggestion result")
    assert sorted(note[0] for note in results) == ["farmer-1", "farmer-2"]
    assert results[0][2] == "Your suggested crop Pigeon pea was added. Tap to see it."
    assert results[0][3]["open_target"] == "/farmer/crops/9"
    # The farmers who suggested it are not sent a second "New Crop Alert!".
    assert [note[0] for note in fakes.kinds("new crop")] == ["farmer-3"]


def test_crop_is_not_saved_if_the_request_was_already_reviewed(fakes):
    suggest(FARMER, "Kadyos")
    as_user(ADMIN)
    client.post("/suggestions/reject", json={"suggestion_ids": [1]})
    response = client.post("/crops", json={**NEW_CROP, "suggestion_ids": [1]})
    assert response.status_code == 409
    assert fakes.added_crops == []
