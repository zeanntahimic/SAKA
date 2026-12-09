"""UC10 SMS Alerts Subscription, added 9 Dec 2026: another number with a code, choosing the SMS types,
and the STOP reply. The sms_subscriptions table is faked in memory."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import config
import main
from access import CurrentUser, get_current_user
from business import sms_alerts
from data import notifications, sms_subscriptions, users
from services import otp, push, sms

FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0730600000", language="English")
OWN, PARENT = "+639179999999", "+639175555555"
ALL_TYPES = {"weather_alerts": True, "planting_season_updates": True, "harvest_reminders": True}


class Table:
    """A tiny in-memory sms_subscriptions table using the real rules of the data functions."""

    def __init__(self, monkeypatch):
        self.rows, self.texted, self.sms_sent, self.pushes = [], [], [], []
        monkeypatch.setattr(users, "get", lambda user_id: {"user_id": user_id, "phone_number": OWN})
        monkeypatch.setattr(sms_subscriptions, "latest_for_user", self.latest_for_user)
        monkeypatch.setattr(sms_subscriptions, "waiting_for_code", self.waiting_for_code)
        monkeypatch.setattr(sms_subscriptions, "active_for_phone",
                            lambda phone: next((r for r in self.rows if r["phone_number"] == phone and r["is_active"]), None))
        monkeypatch.setattr(sms_subscriptions, "add", self.add)
        monkeypatch.setattr(sms_subscriptions, "update", self.update)
        monkeypatch.setattr(sms_subscriptions, "subscribe", self.subscribe)
        monkeypatch.setattr(sms_subscriptions, "unsubscribe",
                            lambda user_id: [r.update(is_active=False) for r in self.rows if r["user_id"] == user_id])
        monkeypatch.setattr(otp, "text_code", lambda phone, language, user_id: self.texted.append(phone) or "654321")
        monkeypatch.setattr(sms, "send_sms", lambda phone, text, purpose, **kw: self.sms_sent.append((phone, text, purpose)) or {})
        monkeypatch.setattr(notifications, "add", lambda row: self.pushes.append(row) or row)
        monkeypatch.setattr(push, "send", lambda *args: 0)

    def latest_for_user(self, user_id):
        mine = sorted((r for r in self.rows if r["user_id"] == user_id),
                      key=lambda r: (r["is_active"], r["subscription_id"]), reverse=True)
        return mine[0] if mine else None

    def waiting_for_code(self, user_id):
        return next((r for r in reversed(self.rows) if r["user_id"] == user_id and not r["is_active"]
                     and not r.get("subscribed_at") and r.get("code_sent_at")), None)

    def add(self, fields):
        row = {"subscription_id": len(self.rows) + 1, "subscribed_at": None, **fields}
        self.rows.append(row)
        return row

    def update(self, subscription_id, fields):
        row = next(r for r in self.rows if r["subscription_id"] == subscription_id)
        row.update(fields)
        return row

    def subscribe(self, user_id, phone, language, psgc):
        return self.add({"user_id": user_id, "phone_number": phone, "is_active": True, "language": language,
                         "subscribed_at": "now", **ALL_TYPES})


@pytest.fixture
def table(monkeypatch):
    main.app.dependency_overrides[get_current_user] = lambda: FARMER
    yield Table(monkeypatch)
    main.app.dependency_overrides.clear()


client = TestClient(main.app)


def test_choose_types_when_subscribing(table):
    body = client.post("/sms/subscribe", json={"types": {**ALL_TYPES, "planting_season_updates": False}}).json()
    assert body["subscribed"] and body["phone_number"] == OWN
    assert body["types"] == {**ALL_TYPES, "planting_season_updates": False}


def test_another_number_needs_its_code(table):
    client.post("/sms/subscribe")
    sent = client.post("/sms/other-number/send-code", json={"phone_number": "0917 555 5555", "types": ALL_TYPES}).json()
    assert sent["sent_to"] == PARENT and table.texted == [PARENT]
    view = client.get("/sms/subscription").json()
    assert view["phone_number"] == OWN and view["subscribed"] and view["waiting_number"] == PARENT  # old one still on

    body = client.post("/sms/other-number/verify", json={"code": "654321"}).json()
    assert body["subscribed"] and body["phone_number"] == PARENT and body["waiting_number"] is None
    assert [r["phone_number"] for r in table.rows if r["is_active"]] == [PARENT]


def test_the_account_number_needs_no_code(table):
    body = client.post("/sms/other-number/send-code", json={"phone_number": OWN, "types": ALL_TYPES}).json()
    assert body["subscribed"] and table.texted == []


def test_other_number_limits(table):
    client.post("/sms/other-number/send-code", json={"phone_number": PARENT, "types": ALL_TYPES})
    assert client.post("/sms/other-number/send-code", json={"phone_number": PARENT, "types": ALL_TYPES}).status_code == 429
    for left in (4, 3, 2, 1):
        assert client.post("/sms/other-number/verify", json={"code": "000000"}).json()["detail"]["tries_left"] == left
    assert client.post("/sms/other-number/verify", json={"code": "000000"}).status_code == 423
    assert client.post("/sms/other-number/verify", json={"code": "654321"}).status_code == 423
    assert not any(r["is_active"] for r in table.rows)


def test_expired_code_and_taken_numbers(table):
    client.post("/sms/other-number/send-code", json={"phone_number": PARENT, "types": ALL_TYPES})
    table.rows[0]["code_sent_at"] = (otp.now() - timedelta(minutes=6)).isoformat()
    assert client.post("/sms/other-number/verify", json={"code": "654321"}).json()["detail"]["code"] == "wrong_code"
    table.add({"user_id": "someone-else", "phone_number": "+639176666666", "is_active": True})
    taken = client.post("/sms/other-number/send-code", json={"phone_number": "+639176666666", "types": ALL_TYPES})
    assert taken.status_code == 409
    assert client.post("/sms/other-number/send-code", json={"phone_number": "123", "types": ALL_TYPES}).status_code == 400


def test_types_can_change_and_none_unsubscribes(table):
    client.post("/sms/subscribe")
    body = client.patch("/sms/types", json={**ALL_TYPES, "harvest_reminders": False}).json()
    assert body["types"]["harvest_reminders"] is False and body["subscribed"]
    none = client.patch("/sms/types", json=dict.fromkeys(ALL_TYPES, False)).json()
    assert none["subscribed"] is False
    assert client.post("/sms/subscribe", json={"types": dict.fromkeys(ALL_TYPES, False)}).status_code == 400


def test_stop_reply_unsubscribes_confirms_and_tells_the_account(table, monkeypatch):
    monkeypatch.setattr(config, "SMS_WEBHOOK_TOKEN", "secret-token")
    client.post("/sms/subscribe")
    payload = {"event": "sms:received", "payload": {"message": " stop ", "phoneNumber": OWN}}
    assert client.post("/sms/incoming?token=wrong", json=payload).status_code == 403
    assert client.post("/sms/incoming?token=secret-token", json=payload).status_code == 204
    assert not table.rows[0]["is_active"]
    assert table.sms_sent[0][0] == OWN and table.sms_sent[0][2] == sms.STOP_REPLY and "STOP" not in table.sms_sent[0][1]
    assert table.pushes[0]["notification_type"] == "sms stopped"


def test_other_texts_and_unknown_numbers_change_nothing(table, monkeypatch):
    monkeypatch.setattr(config, "SMS_WEBHOOK_TOKEN", "secret-token")
    client.post("/sms/subscribe")
    assert sms_alerts.stop_reply(OWN, "Thank you") is False
    assert sms_alerts.stop_reply("+639170000000", "STOP") is False
    assert table.rows[0]["is_active"] and table.sms_sent == []


def test_no_token_set_means_no_stop_replies(table, monkeypatch):
    monkeypatch.setattr(config, "SMS_WEBHOOK_TOKEN", "")
    assert client.post("/sms/incoming?token=", json={"message": "STOP", "phoneNumber": OWN}).status_code == 403
