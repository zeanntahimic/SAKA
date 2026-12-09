"""Admin Control (UC6): add and edit crops, checks, change log, notifications, harvest date updates."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from business import notifications as notifications_business
from data import app_config, change_log, crops, harvest_reminders, my_crops, users
from services import clock

ADMIN = CurrentUser(user_id="admin-1", role="admin", admin_status="Active", psgc_code="0730600000", language="English")
FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0730600000", language="English")
PENDING = CurrentUser(user_id="admin-2", role="admin", admin_status="Pending", psgc_code=None, language="English")

PECHAY = {
    "crop_id": 4, "name_english": "Pechay", "name_filipino": "Pechay", "name_cebuano": "Petsay", "local_names": [],
    "description_english": None, "description_cebuano": None, "crop_type": "Vegetables", "best_season": "Dry", "planting_season_start": 12,
    "days_to_harvest": 35, "ideal_temp_min": 18, "ideal_temp_max": 22, "max_rainfall": 30, "is_hidden": False,
    "last_updated": "2026-12-05T10:00:00+00:00",
}
NEW_CROP = {
    "name_english": "Tomato", "name_filipino": "Kamatis", "name_cebuano": "Kamatis", "local_names": ["Tamatis"],
    "crop_type": "Vegetables", "best_season": "Dry", "planting_season_start": 10, "days_to_harvest": 70,
    "ideal_temp_min": 20, "ideal_temp_max": 27, "max_rainfall": 40,
}


class Fakes:
    def __init__(self, monkeypatch):
        self.crops = {4: dict(PECHAY)}
        self.log, self.notified, self.entries, self.reminders = [], [], {}, {}
        monkeypatch.setattr(clock, "today", lambda: date(2026, 12, 6))
        monkeypatch.setattr(app_config, "get_number", lambda key: 0.15)
        monkeypatch.setattr(crops, "get", lambda crop_id: self.crops.get(crop_id))
        monkeypatch.setattr(crops, "names", lambda: list(self.crops.values()))
        monkeypatch.setattr(crops, "add", self.add)
        monkeypatch.setattr(crops, "update", self.update)
        monkeypatch.setattr(change_log, "add", lambda row: self.log.append(row) or row)
        monkeypatch.setattr(users, "active_admin_ids", lambda: ["admin-1", "admin-3"])
        monkeypatch.setattr(users, "ids_for_farmer_features", lambda: ["farmer-1", "farmer-2"])
        monkeypatch.setattr(users, "display_name", lambda user_id: "Ana Cruz")
        monkeypatch.setattr(my_crops, "for_crop", lambda crop_id: [e for e in self.entries.values() if e["crop_id"] == crop_id])
        monkeypatch.setattr(my_crops, "update", lambda entry_id, fields: self.entries[entry_id].update(fields) or self.entries[entry_id])
        monkeypatch.setattr(harvest_reminders, "replace_for_entry", lambda entry_id, rows: self.reminders.__setitem__(entry_id, rows))
        monkeypatch.setattr(
            notifications_business, "notify",
            lambda user_id, kind, setting, title, message, **extra: self.notified.append((user_id, kind, message)) or {},
        )
        # crops.py imported notify directly, so replace it there too.
        from business import crops as crops_business
        monkeypatch.setattr(crops_business, "notify", notifications_business.notify)

    def add(self, row):
        row = {**row, "crop_id": 6, "last_updated": "2026-12-06T01:00:00+00:00"}
        self.crops[6] = row
        return row

    def update(self, crop_id, fields):
        self.crops[crop_id].update(fields, last_updated="2026-12-06T02:00:00+00:00")
        return self.crops[crop_id]


@pytest.fixture
def fakes(monkeypatch):
    main.app.dependency_overrides[get_current_user] = lambda: ADMIN
    yield Fakes(monkeypatch)
    main.app.dependency_overrides.clear()


client = TestClient(main.app)


def edit(**changes):
    return {**{k: v for k, v in PECHAY.items() if k != "crop_id"}, **changes}


# --- who may use it ------------------------------------------------------------------------


@pytest.mark.parametrize("user", [FARMER, PENDING])
def test_only_active_admins_can_add(fakes, user):
    main.app.dependency_overrides[get_current_user] = lambda: user
    assert client.post("/crops", json=NEW_CROP).status_code == 403


# --- adding ----------------------------------------------------------------------------------


def test_add_saves_logs_and_notifies(fakes):
    response = client.post("/crops", json=NEW_CROP)
    assert response.status_code == 200
    assert response.json()["crop"]["name_english"] == "Tomato"
    assert fakes.log[0]["action"] == "add" and fakes.log[0]["old_details"] is None
    assert fakes.log[0]["new_details"]["local_names"] == ["Tamatis"]
    kinds = [(user, kind) for user, kind, _ in fakes.notified]
    assert ("admin-3", "admin crop change") in kinds and ("admin-1", "admin crop change") not in kinds
    assert ("farmer-1", "new crop") in kinds and ("farmer-2", "new crop") in kinds
    assert "New Crop Alert! Tomato is now in SAKA." in [message for _, _, message in fakes.notified]


def test_hidden_new_crop_sends_no_new_crop_alert(fakes):
    client.post("/crops", json={**NEW_CROP, "is_hidden": True})
    assert all(kind != "new crop" for _, kind, _ in fakes.notified)


def test_missing_and_invalid_fields_are_named(fakes):
    body = {**NEW_CROP, "name_filipino": "  ", "days_to_harvest": 0, "ideal_temp_min": 30, "ideal_temp_max": 20, "planting_season_start": 13}
    response = client.post("/crops", json=body)
    assert response.status_code == 400
    assert response.json()["detail"]["fields"] == {
        "name_filipino": "required",
        "planting_season_start": "invalid",
        "days_to_harvest": "invalid",
        "ideal_temp_max": "invalid",
    }
    assert fakes.log == []


def test_days_to_harvest_must_be_a_whole_number(fakes):
    response = client.post("/crops", json={**NEW_CROP, "days_to_harvest": 30.5})
    assert response.json()["detail"]["fields"] == {"days_to_harvest": "invalid"}


def test_only_one_temperature_is_not_enough(fakes):
    response = client.post("/crops", json={**NEW_CROP, "ideal_temp_max": None})
    assert response.json()["detail"]["fields"] == {"ideal_temp_max": "required"}


def test_name_of_another_crop_says_crop_already_exists(fakes):
    response = client.post("/crops", json={**NEW_CROP, "name_cebuano": "petsay"})
    assert response.status_code == 409
    assert response.json()["detail"]["message"] == "Crop already exists."
    assert response.json()["detail"]["fields"] == {"name_cebuano": "duplicate"}


# --- editing ---------------------------------------------------------------------------------


def test_edit_logs_only_what_changed(fakes):
    response = client.patch("/crops/4", json=edit(max_rainfall=35))
    assert response.status_code == 200
    assert fakes.log == [{"admin_id": "admin-1", "crop_id": 4, "action": "edit", "old_details": {"max_rainfall": 30}, "new_details": {"max_rainfall": 35}}]


def test_a_crop_may_keep_its_own_names(fakes):
    assert client.patch("/crops/4", json=edit(description_cebuano="Itanom sa...")).status_code == 200


def test_english_description_is_saved_and_logged(fakes):
    assert client.patch("/crops/4", json=edit(description_english="  Pechay grows fast.  ")).status_code == 200
    assert fakes.log[-1]["new_details"] == {"description_english": "Pechay grows fast."}


def test_hiding_is_logged_as_hide(fakes):
    client.patch("/crops/4", json=edit(is_hidden=True))
    assert [row["action"] for row in fakes.log] == ["hide"]
    client.patch("/crops/4", json=edit(is_hidden=False, last_updated=fakes.crops[4]["last_updated"]))
    assert [row["action"] for row in fakes.log] == ["hide", "unhide"]


def test_nothing_changed_logs_nothing(fakes):
    client.patch("/crops/4", json=edit())
    assert fakes.log == [] and fakes.notified == []


def test_second_admin_gets_the_latest_version(fakes):
    fakes.crops[4]["last_updated"] = "2026-12-06T03:00:00+00:00"  # someone saved after this admin opened it
    response = client.patch("/crops/4", json=edit(max_rainfall=35))
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "changed_by_other"
    assert response.json()["detail"]["crop"]["crop_id"] == 4
    assert fakes.log == []


def test_same_moment_written_differently_is_not_a_conflict(fakes):
    assert client.patch("/crops/4", json=edit(max_rainfall=35, last_updated="2026-12-05T10:00:00Z")).status_code == 200


def test_new_days_to_harvest_moves_my_crops_dates_and_tells_farmers(fakes):
    fakes.entries[9] = {"entry_id": 9, "user_id": "farmer-1", "crop_id": 4, "planting_date": "2026-12-01", "estimated_harvest_date": "2027-01-05"}
    client.patch("/crops/4", json=edit(days_to_harvest=40))
    assert fakes.entries[9]["estimated_harvest_date"] == "2027-01-10"
    assert fakes.entries[9]["early_harvest_start"] == "2027-01-04"  # 40 x 15% = 6 days before
    assert [row["send_date"] for row in fakes.reminders[9]] == ["2027-01-07", "2027-01-10"]
    assert ("farmer-1", "harvest date changed",
            "The harvest time of Pechay was updated. New estimated harvest date: Jan 10.") in fakes.notified


def test_unknown_crop_is_404(fakes):
    assert client.patch("/crops/99", json=edit()).status_code == 404


# --- Delete (wf_11a) ---------------------------------------------------------------------------


def fake_delete(fakes, monkeypatch, in_use_at_delete=False):
    def delete(crop_id):
        if in_use_at_delete:
            raise crops.CropInUse()
        fakes.crops.pop(crop_id)

    monkeypatch.setattr(crops, "delete", delete)


@pytest.mark.parametrize("user", [FARMER, PENDING])
def test_only_active_admins_can_delete(fakes, monkeypatch, user):
    fake_delete(fakes, monkeypatch)
    main.app.dependency_overrides[get_current_user] = lambda: user
    assert client.delete("/crops/4").status_code == 403
    assert 4 in fakes.crops


def test_delete_removes_logs_whole_crop_and_tells_other_admins(fakes, monkeypatch):
    fake_delete(fakes, monkeypatch)
    response = client.delete("/crops/4")
    assert response.status_code == 200
    assert 4 not in fakes.crops
    entry = fakes.log[-1]
    assert entry["action"] == "delete" and entry["crop_id"] == 4 and entry["new_details"] is None
    assert entry["old_details"]["name_english"] == "Pechay" and entry["old_details"]["days_to_harvest"] == 35
    assert [n[0] for n in fakes.notified] == ["admin-3"]  # not the admin who deleted it, no farmers
    assert "deleted Pechay" in fakes.notified[0][2]


def test_crop_in_my_crops_cannot_be_deleted(fakes, monkeypatch):
    fake_delete(fakes, monkeypatch)
    fakes.entries[1] = {"entry_id": 1, "crop_id": 4, "user_id": "farmer-1", "planting_date": "2026-11-01"}
    response = client.delete("/crops/4")
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "in_my_crops"
    assert 4 in fakes.crops and fakes.log == [] and fakes.notified == []


def test_crop_planted_during_the_delete_is_kept(fakes, monkeypatch):
    fake_delete(fakes, monkeypatch, in_use_at_delete=True)
    response = client.delete("/crops/4")
    assert response.status_code == 409
    assert fakes.log == []


def test_deleting_unknown_crop_is_404(fakes, monkeypatch):
    fake_delete(fakes, monkeypatch)
    assert client.delete("/crops/99").status_code == 404


# --- photo (UC6) ---------------------------------------------------------------------------

import base64  # noqa: E402

from data import crop_photos  # noqa: E402

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 100


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


@pytest.fixture
def uploads(monkeypatch):
    stored = []
    monkeypatch.setattr(crop_photos, "upload", lambda name, data, kind: stored.append((name, len(data), kind)))
    return stored


def test_photo_is_uploaded_and_logged(fakes, uploads):
    response = client.put("/crops/4/photo", json={"image_base64": b64(JPEG), "photo_source": " Jose Potracio, CC BY "})
    assert response.status_code == 200
    name, size, kind = uploads[0]
    assert name.startswith("crop-4-") and name.endswith(".jpg") and kind == "image/jpeg"
    assert fakes.crops[4]["photo"] == name and fakes.crops[4]["photo_source"] == "Jose Potracio, CC BY"
    assert fakes.log[-1]["action"] == "edit" and fakes.log[-1]["new_details"]["photo"] == name
    assert client.put("/crops/4/photo", json={"image_base64": b64(PNG), "photo_source": "x"}).status_code == 200
    assert uploads[1][0].endswith(".png")


def test_photo_must_be_jpg_or_png_up_to_2_mb_with_a_source(fakes, uploads):
    def fields(body):
        return client.put("/crops/4/photo", json=body).json()["detail"]["fields"]

    assert fields({"image_base64": b64(b"GIF89a" + b"0" * 10), "photo_source": "x"}) == {"photo": "invalid_type"}
    assert fields({"image_base64": b64(JPEG + b"0" * (2 * 1024 * 1024)), "photo_source": "x"}) == {"photo": "too_big"}
    assert fields({"image_base64": "not base64!", "photo_source": "x"}) == {"photo": "invalid_type"}
    assert fields({"image_base64": b64(JPEG), "photo_source": " "}) == {"photo_source": "required"}
    assert fields({"photo_source": "x"}) == {"photo": "required"}  # no photo yet, none sent
    assert uploads == []


def test_photo_source_alone_and_remove(fakes, uploads):
    fakes.crops[4].update(photo="pechay.jpg", photo_source="Old")
    client.put("/crops/4/photo", json={"photo_source": "New credit"})
    assert fakes.crops[4]["photo"] == "pechay.jpg" and fakes.crops[4]["photo_source"] == "New credit" and uploads == []
    assert client.delete("/crops/4/photo").status_code == 200
    assert fakes.crops[4]["photo"] is None
    assert fakes.log[-1]["old_details"] == {"photo": "pechay.jpg", "photo_source": "New credit"}


def test_only_admins_set_photos(fakes, uploads):
    main.app.dependency_overrides[get_current_user] = lambda: FARMER
    assert client.put("/crops/4/photo", json={"image_base64": b64(JPEG), "photo_source": "x"}).status_code == 403


# --- Crop Database list: "In N My Crops" and quick Hide / Unhide (wf_11) -------------------------------


def test_my_crops_counts_per_crop(fakes, monkeypatch):
    monkeypatch.setattr(my_crops, "crop_places", lambda: [
        {"crop_id": 4, "psgc_code": "a"}, {"crop_id": 4, "psgc_code": "b"}, {"crop_id": 7, "psgc_code": "a"}])
    assert client.get("/crops/in-my-crops").json() == {"4": 2, "7": 1}


def test_hide_and_unhide_from_the_list(fakes):
    assert client.post("/crops/4/visibility", json={"is_hidden": True}).json()["crop"]["is_hidden"] is True
    assert client.post("/crops/4/visibility", json={"is_hidden": True}).status_code == 200  # already hidden: nothing new
    client.post("/crops/4/visibility", json={"is_hidden": False})
    assert [row["action"] for row in fakes.log] == ["hide", "unhide"]
    assert [user for user, kind, _ in fakes.notified] == ["admin-3", "admin-3"]  # the other admin, each time
    assert client.post("/crops/99/visibility", json={"is_hidden": True}).status_code == 404


def test_farmers_cannot_use_the_list_tools(fakes):
    main.app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id="farmer-1", role="farmer", admin_status=None, psgc_code=None, language="English")
    assert client.get("/crops/in-my-crops").status_code == 403
    assert client.post("/crops/4/visibility", json={"is_hidden": True}).status_code == 403
