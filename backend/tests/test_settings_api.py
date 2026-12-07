"""Settings (UC13): location, preferences, offline toggles, admin profile and delete account."""

import pytest
from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from data import locations, my_crops, notification_settings, notifications, saved_crops, users
from services import push

FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0702211000", language="English")
ADMIN = CurrentUser(user_id="admin-1", role="admin", admin_status="Active", psgc_code="0702211000", language="English")
BOGO = {"psgc_code": "0702211000", "province": "Cebu", "city_municipality": "City of Bogo", "latitude": 11, "longitude": 124}


class Fakes:
    def __init__(self, monkeypatch):
        self.updates, self.saved_offline, self.my_offline, self.sent, self.deleted = [], {}, {}, [], []
        monkeypatch.setattr(locations, "get", lambda code: BOGO if code == BOGO["psgc_code"] else None)
        monkeypatch.setattr(users, "update", lambda user_id, fields: self.updates.append((user_id, fields)))
        monkeypatch.setattr(users, "master_admin_ids", lambda: ["master-1"])
        monkeypatch.setattr(users, "display_name", lambda user_id: "Test Admin")
        monkeypatch.setattr(users, "delete_account", lambda user_id: self.deleted.append(user_id))
        monkeypatch.setattr(saved_crops, "get", lambda saved_id: {"saved_id": saved_id, "user_id": "farmer-1" if saved_id == 1 else "someone-else"})
        monkeypatch.setattr(saved_crops, "set_available_offline", lambda saved_id, value: self.saved_offline.update({saved_id: value}))
        monkeypatch.setattr(saved_crops, "set_all_offline", lambda user_id, value: self.saved_offline.update({"all": value}))
        monkeypatch.setattr(my_crops, "get", lambda entry_id: {"entry_id": entry_id, "user_id": "farmer-1"})
        monkeypatch.setattr(my_crops, "update", lambda entry_id, fields: self.my_offline.update({entry_id: fields["available_offline"]}))
        monkeypatch.setattr(my_crops, "set_all_offline", lambda user_id, value: self.my_offline.update({"all": value}))
        monkeypatch.setattr(notification_settings, "is_on", lambda user_id, setting: False)  # Master Admin alerts ignore this
        monkeypatch.setattr(notifications, "add", lambda row: self.sent.append(row) or row)
        monkeypatch.setattr(push, "send", lambda *args: 0)
        self.toggles = []
        monkeypatch.setattr(notification_settings, "save", lambda user_id, fields: self.toggles.append(fields))


@pytest.fixture
def fakes(monkeypatch):
    return Fakes(monkeypatch)


def client_as(user):
    main.app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(main.app)


@pytest.fixture(autouse=True)
def clear_overrides():
    yield
    main.app.dependency_overrides.clear()


def test_change_location_to_a_listed_city(fakes):
    response = client_as(FARMER).patch("/settings/location", json={"psgc_code": "0702211000"})
    assert response.status_code == 200
    assert response.json()["message"] == "Location updated. Forecasts, alerts, and seasons now use your new location."
    assert fakes.updates == [("farmer-1", {"psgc_code": "0702211000"})]


def test_unknown_city_is_refused(fakes):
    assert client_as(FARMER).patch("/settings/location", json={"psgc_code": "999"}).status_code == 400
    assert fakes.updates == []


def test_language_and_text_size_are_saved(fakes):
    assert client_as(FARMER).patch("/settings/preferences", json={"language": "Cebu-Bisaya", "text_size": "Large"}).status_code == 204
    assert fakes.updates == [("farmer-1", {"language": "Cebu-Bisaya", "text_size": "Large"})]
    assert client_as(FARMER).patch("/settings/preferences", json={"language": "Filipino"}).status_code == 422


def test_offline_toggles_only_for_own_crops(fakes):
    client = client_as(FARMER)
    assert client.patch("/settings/offline/saved/1", json={"available_offline": False}).status_code == 204
    assert client.patch("/settings/offline/saved/2", json={"available_offline": False}).status_code == 404
    assert client.patch("/settings/offline/my-crops/7", json={"available_offline": True}).status_code == 204
    assert fakes.saved_offline == {1: False} and fakes.my_offline == {7: True}


def test_remove_all_turns_every_crop_off(fakes):
    assert client_as(FARMER).post("/settings/offline/remove-all").status_code == 204
    assert fakes.saved_offline == {"all": False} and fakes.my_offline == {"all": False}


def test_only_admins_edit_a_profile_and_master_admins_are_told(fakes):
    profile = {"first_name": "Jose", "last_name": "Potracio", "office_or_organization": "Bogo MAO", "position": "Technician"}
    assert client_as(FARMER).patch("/settings/profile", json=profile).status_code == 403
    assert client_as(ADMIN).patch("/settings/profile", json=profile).status_code == 200
    assert [row["user_id"] for row in fakes.sent] == ["master-1"]


def test_delete_account(fakes):
    assert client_as(FARMER).delete("/settings/account").status_code == 204
    assert fakes.deleted == ["farmer-1"] and fakes.sent == []


def test_admin_deleting_their_account_tells_master_admins(fakes):
    assert client_as(ADMIN).delete("/settings/account").status_code == 204
    assert fakes.sent[0]["message"] == "Test Admin deleted their admin account."


def test_notification_types_are_saved_right_away(fakes):
    assert client_as(FARMER).patch("/settings/notifications", json={"weather_alerts": False}).status_code == 204
    assert fakes.toggles == [{"weather_alerts": False}]


def test_farmers_cannot_change_admin_notification_types(fakes):
    assert client_as(FARMER).patch("/settings/notifications", json={"admin_crop_changes": False}).status_code == 403
    assert client_as(ADMIN).patch("/settings/notifications", json={"admin_crop_changes": False}).status_code == 204
