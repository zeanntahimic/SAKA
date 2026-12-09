"""UC14 Master Admin Dashboard: invite links, admin sign-up through a link, verify / decline /
deactivate, and the change log with Undo. The database and Supabase Auth are faked."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from business import admin_accounts, crop_changes
from business import crops as crops_business
from data import change_log, crops, invite_links, locations, my_crops, notification_settings, sms_subscriptions, users
from services import clock, otp

NOW = datetime(2026, 12, 9, 9, 0, tzinfo=clock.MANILA)
MASTER = CurrentUser(user_id="master-1", role="master_admin", admin_status=None, psgc_code=None, language="English")
ADMIN = CurrentUser(user_id="admin-1", role="admin", admin_status="Active", psgc_code="0730600000", language="English")
PECHAY = {
    "crop_id": 4, "name_english": "Pechay", "name_filipino": "Pechay", "name_cebuano": "Petsay", "local_names": [],
    "description_english": None, "description_cebuano": None, "crop_type": "Vegetables", "best_season": "Dry",
    "planting_season_start": 12, "days_to_harvest": 35, "ideal_temp_min": 18, "ideal_temp_max": 22, "max_rainfall": 30,
    "is_hidden": False, "photo": None, "photo_source": None, "last_updated": "2026-12-05T10:00:00+00:00",
}


class Fakes:
    def __init__(self, monkeypatch):
        self.links, self.people, self.crops, self.log = {}, {}, {4: dict(PECHAY)}, []
        self.notified, self.codes_sent, self.verified_phones, self.planted = [], [], set(), set()
        self.settings = {}
        monkeypatch.setattr(clock, "now", lambda: NOW)
        # invite links
        monkeypatch.setattr(invite_links, "add", self.add_link)
        monkeypatch.setattr(invite_links, "get", lambda invite_id: self.links.get(invite_id))
        monkeypatch.setattr(invite_links, "find_by_code", lambda code: next((l for l in self.links.values() if l["link_code"] == code), None))
        monkeypatch.setattr(invite_links, "newest", lambda limit=50: sorted(self.links.values(), key=lambda l: l["created_at"], reverse=True))
        monkeypatch.setattr(invite_links, "update", lambda invite_id, fields: self.links[invite_id].update(fields))
        # accounts
        monkeypatch.setattr(users, "find_by_phone", lambda phone: next((u for u in self.people.values() if u["phone_number"] == phone), None))
        monkeypatch.setattr(users, "get", lambda user_id: self.people.get(user_id))
        monkeypatch.setattr(users, "update", lambda user_id, fields: self.people[user_id].update(fields))
        monkeypatch.setattr(users, "create_invited", self.create_invited)
        monkeypatch.setattr(users, "admins", lambda: [u for u in self.people.values() if u["role"] == "admin"])
        monkeypatch.setattr(users, "master_admin_ids", lambda: ["master-1"])
        monkeypatch.setattr(users, "active_admin_ids", lambda: [u["user_id"] for u in self.people.values()
                                                                if u["role"] == "admin" and u.get("admin_status") == "Active"])
        monkeypatch.setattr(users, "names_for", lambda ids: {i: "Test Name" for i in ids})
        monkeypatch.setattr(users, "display_name", lambda user_id: "Test Name")
        monkeypatch.setattr(locations, "exists", lambda code: code == "0730600000")
        monkeypatch.setattr(otp, "is_phone_verified", lambda user_id: self.people[user_id]["phone_number"] in self.verified_phones)
        monkeypatch.setattr(otp, "ensure_auth_user", lambda phone: f"user-{phone[-4:]}")
        monkeypatch.setattr(otp, "send_code", lambda phone: self.codes_sent.append(phone))
        monkeypatch.setattr(notification_settings, "create_defaults", lambda user_id: None)
        monkeypatch.setattr(notification_settings, "save", lambda user_id, fields: self.settings.setdefault(user_id, {}).update(fields))
        monkeypatch.setattr(sms_subscriptions, "latest_for_user", lambda user_id: None)
        monkeypatch.setattr(sms_subscriptions, "replace_pending", lambda *args, **kwargs: None)
        # crops and change log
        monkeypatch.setattr(crops, "get", lambda crop_id: self.crops.get(crop_id))
        monkeypatch.setattr(crops, "names", lambda: list(self.crops.values()))
        monkeypatch.setattr(crops, "add", self.add_crop)
        monkeypatch.setattr(crops, "update", lambda crop_id, fields: self.crops[crop_id].update(fields) or self.crops[crop_id])
        monkeypatch.setattr(crops, "delete", lambda crop_id: self.crops.pop(crop_id))
        monkeypatch.setattr(my_crops, "for_crop", lambda crop_id: [{"crop_id": crop_id}] if crop_id in self.planted else [])
        monkeypatch.setattr(change_log, "add", self.add_log)
        monkeypatch.setattr(change_log, "get", lambda log_id: next((e for e in self.log if e["log_id"] == log_id), None))
        monkeypatch.setattr(change_log, "newest", lambda limit=100: list(reversed(self.log)))
        monkeypatch.setattr(change_log, "mark_undone", lambda log_id, by, reason: change_log.get(log_id).update(undone_by=by, undo_reason=reason))
        record = lambda user_id, kind, setting, title, message, **extra: self.notified.append((user_id, kind, message)) or {}
        for module in (admin_accounts, crop_changes, crops_business):
            monkeypatch.setattr(module, "notify", record)
        monkeypatch.setattr(crops_business, "recalculate_harvest_dates", lambda crop: self.notified.append(("recalc", crop["crop_id"], "")))

    def add_link(self, row):
        row = {**row, "invite_id": len(self.links) + 1, "cancelled_by": None}
        self.links[row["invite_id"]] = row
        return row

    def create_invited(self, user_id, phone, psgc, language):
        self.people[user_id] = {"user_id": user_id, "phone_number": phone, "role": "farmer", "psgc_code": psgc,
                                "admin_status": None, "locked_until": None}

    def add_person(self, user_id, phone, role="farmer", status=None, verified=True):
        self.people[user_id] = {"user_id": user_id, "phone_number": phone, "role": role, "admin_status": status,
                                "first_name": "Jose", "last_name": "Potracio", "locked_until": None}
        if verified:
            self.verified_phones.add(phone)

    def add_crop(self, row):
        row = {**row, "last_updated": "2026-12-09T01:00:00+00:00"}
        self.crops[row["crop_id"]] = row
        return row

    def add_log(self, row):
        row = {"undone_by": None, "undo_reason": None, "changed_at": NOW.isoformat(), **row, "log_id": len(self.log) + 1}
        self.log.append(row)
        return row


@pytest.fixture
def fakes(monkeypatch):
    main.app.dependency_overrides[get_current_user] = lambda: MASTER
    yield Fakes(monkeypatch)
    main.app.dependency_overrides.clear()


client = TestClient(main.app)

SIGN_UP = {
    "first_name": "Jose", "last_name": "Potracio", "affiliation": "Government Personnel",
    "office_or_organization": "Talisay City Agriculture Office", "position": "Municipal Agriculturist",
    "phone_number": "09175550456", "psgc_code": "0730600000", "responsibility_accepted": True,
}


def new_link():
    return client.post("/master-admin/invites", json={"invitee_name": "Jose Potracio"}).json()


# --- rules ---------------------------------------------------------------------------------

def test_link_expires_after_7_days():
    link = {"status": "Unused", "expires_at": (NOW + timedelta(days=7)).isoformat()}
    assert admin_accounts.link_status(link, NOW) == "Unused"
    assert admin_accounts.link_status(link, NOW + timedelta(days=7)) == "Expired"
    assert admin_accounts.link_status({**link, "status": "Used"}, NOW + timedelta(days=8)) == "Used"


def test_pasted_link_or_code():
    assert admin_accounts.code_from("saka://invite/abc123") == "abc123"
    assert admin_accounts.code_from("Join SAKA as an admin: saka://invite/abc123 (7 days)") == "abc123"
    assert admin_accounts.code_from("  abc123  ") == "abc123"


# --- invite links --------------------------------------------------------------------------

def test_only_master_admin_manages_invites(fakes):
    main.app.dependency_overrides[get_current_user] = lambda: ADMIN
    assert client.post("/master-admin/invites", json={}).status_code == 403
    assert client.get("/master-admin/admins").status_code == 403
    assert client.get("/master-admin/change-log").status_code == 403


def test_new_link_is_unused_for_7_days(fakes):
    link = new_link()
    assert link["status"] == "Unused" and link["days_left"] == 7
    assert link["link"] == "saka://invite/" + link["link_code"]
    assert fakes.links[1]["created_by"] == "master-1"


def test_cancel_only_unused(fakes):
    new_link()
    assert client.post("/master-admin/invites/1/cancel").json()["status"] == "Cancelled"
    assert fakes.links[1]["cancelled_by"] == "master-1"
    response = client.post("/master-admin/invites/1/cancel")
    assert response.status_code == 409 and response.json()["detail"]["code"] == "invite_not_unused"


def test_expired_link_is_saved_as_expired_and_shows_dates(fakes):
    link = new_link()
    fakes.links[1]["expires_at"] = (NOW - timedelta(minutes=1)).isoformat()
    response = client.get(f"/auth/invite/{link['link_code']}")
    assert response.status_code == 410 and response.json()["detail"]["code"] == "invite_expired"
    assert response.json()["detail"]["expires_at"] and fakes.links[1]["status"] == "Expired"


def test_unknown_or_used_link_is_invalid(fakes):
    assert client.get("/auth/invite/nope").json()["detail"]["message"] == admin_accounts.INVALID_LINK
    link = new_link()
    fakes.links[1]["status"] = "Used"
    assert client.get(f"/auth/invite/{link['link_code']}").status_code == 409


# --- admin sign-up -------------------------------------------------------------------------

def test_new_number_signs_up_and_becomes_pending_only_after_the_code(fakes):
    link = new_link()
    response = client.post("/auth/invite/sign-up", json={**SIGN_UP, "link": link["link"]})
    assert response.status_code == 200 and response.json()["resend_purpose"] == "signup"
    user = fakes.people["user-0456"]
    assert user["role"] == "farmer" and fakes.links[1]["status"] == "Unused"  # left now: link still Unused
    assert fakes.codes_sent == ["+639175550456"]

    assert admin_accounts.finish_invited_sign_up(user) is True  # the right code
    assert user["role"] == "admin" and user["admin_status"] == "Pending"
    assert fakes.links[1]["status"] == "Used"
    assert fakes.notified[-1][0] == "master-1"
    assert admin_accounts.finish_invited_sign_up(user) is False  # once only


def test_missing_details_are_named(fakes):
    link = new_link()
    body = {**SIGN_UP, "link": link["link"], "first_name": " ", "affiliation": "Other", "responsibility_accepted": False}
    fields = client.post("/auth/invite/sign-up", json=body).json()["detail"]["fields"]
    assert fields == {"first_name": "required", "affiliation_other": "required", "responsibility_accepted": "required"}


def test_farmer_number_is_upgraded(fakes):
    fakes.add_person("farmer-1", "+639175550456")
    link = new_link()
    response = client.post("/auth/invite/sign-up", json={**SIGN_UP, "link": link["link"], "push_alerts": False})
    assert response.json()["resend_purpose"] == "login"
    assert fakes.people["farmer-1"]["upgraded_from_farmer"] is True
    assert fakes.settings["farmer-1"] == dict.fromkeys(admin_accounts.ADMIN_ALERT_SETTINGS, False)


def test_active_admin_cannot_sign_up_again(fakes):
    fakes.add_person("admin-9", "+639175550456", role="admin", status="Active")
    link = new_link()
    assert client.post("/auth/invite/sign-up", json={**SIGN_UP, "link": link["link"]}).json()["detail"]["code"] == "already_admin"


# --- verify / decline / deactivate ---------------------------------------------------------

def test_verify_decline_deactivate(fakes):
    fakes.add_person("a1", "+639170000001", role="admin", status="Pending")
    fakes.add_person("a2", "+639170000002", role="admin", status="Pending")
    assert [a["admin_status"] for a in client.get("/master-admin/admins").json()] == ["Pending", "Pending"]

    assert client.post("/master-admin/admins/a1/verify").json()["admin_status"] == "Active"
    assert fakes.people["a1"]["verified_by"] == "master-1"
    assert client.post("/master-admin/admins/a2/decline").json()["admin_status"] == "Declined"
    assert client.post("/master-admin/admins/a2/verify").status_code == 409  # no longer Pending

    response = client.post("/master-admin/admins/a1/deactivate", json={"reason": "Left the office"})
    assert response.json()["admin_status"] == "Deactivated"
    assert fakes.people["a1"]["deactivated_by"] == "master-1"
    assert "Left the office" in fakes.notified[-1][2]
    assert client.get("/master-admin/admins").json()[0]["phone_number"] == "+63917****001"


def test_deactivated_admin_gets_only_farmer_features():
    user = CurrentUser(user_id="a1", role="admin", admin_status="Deactivated", psgc_code=None, language="English")
    assert user.feature_roles() == {"farmer"}


# --- change log and undo -------------------------------------------------------------------

def test_undo_edit_restores_old_details_and_recalculates(fakes):
    fakes.crops[4]["days_to_harvest"] = 40
    fakes.add_log({"admin_id": "admin-1", "crop_id": 4, "action": "edit",
                   "old_details": {"days_to_harvest": 35}, "new_details": {"days_to_harvest": 40}})
    log = client.get("/master-admin/change-log").json()
    assert log[0]["changes"] == [{"field": "days_to_harvest", "old": 35, "new": 40}] and log[0]["can_undo"]

    assert client.post("/master-admin/change-log/1/undo", json={"reason": "Wrong value"}).status_code == 200
    assert fakes.crops[4]["days_to_harvest"] == 35
    assert ("recalc", 4, "") in fakes.notified
    assert fakes.log[0]["undone_by"] == "master-1" and fakes.log[1]["action"] == "undo"
    newest = client.get("/master-admin/change-log").json()
    assert newest[0]["action"] == "undo" and not newest[0]["can_undo"] and newest[1]["undone"]
    assert client.post("/master-admin/change-log/1/undo", json={}).json()["detail"]["code"] == "already_undone"
    assert client.post("/master-admin/change-log/2/undo", json={}).json()["detail"]["code"] == "cannot_undo_undo"


def test_undo_add_is_refused_while_in_my_crops(fakes):
    fakes.add_log({"admin_id": "admin-1", "crop_id": 4, "action": "add", "old_details": None, "new_details": PECHAY})
    fakes.planted.add(4)
    assert client.post("/master-admin/change-log/1/undo", json={}).json()["detail"]["code"] == "in_my_crops"
    fakes.planted.clear()
    assert client.post("/master-admin/change-log/1/undo", json={}).status_code == 200
    assert 4 not in fakes.crops


def test_undo_delete_brings_the_crop_back_with_its_id(fakes):
    deleted = fakes.crops.pop(4)
    fakes.add_log({"admin_id": "admin-1", "crop_id": 4, "action": "delete", "old_details": deleted, "new_details": None})
    assert client.post("/master-admin/change-log/1/undo", json={}).status_code == 200
    assert fakes.crops[4]["name_english"] == "Pechay"


def test_undo_hide_and_admins_are_told(fakes):
    fakes.add_person("admin-1", "+639170000009", role="admin", status="Active")
    fakes.crops[4]["is_hidden"] = True
    fakes.add_log({"admin_id": "admin-1", "crop_id": 4, "action": "hide",
                   "old_details": {"is_hidden": False}, "new_details": {"is_hidden": True}})
    client.post("/master-admin/change-log/1/undo", json={"reason": "Still in season"})
    assert fakes.crops[4]["is_hidden"] is False
    assert fakes.notified[-1][0] == "admin-1" and "Still in season" in fakes.notified[-1][2]


def test_verified_admin_gets_the_admin_tour_next(fakes):
    """UC15: verifying sets tour_seen back to false, so the admin tour starts at the next log in
    (even for a farmer who already saw the farmer tour)."""
    fakes.add_person("a1", "+639170000001", role="admin", status="Pending")
    fakes.people["a1"]["tour_seen"] = True
    client.post("/master-admin/admins/a1/verify")
    assert fakes.people["a1"]["tour_seen"] is False
