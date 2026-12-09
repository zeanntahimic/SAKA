"""Settings > Account > Change phone number (UC13): a code to the new number, same limits as every code,
SMS alerts move only if they went to the old account number."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from business import settings
from data import sms_subscriptions, users
from services import otp

FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0702211000", language="English")
OLD, NEW = "+639170000001", "+639170000002"


class Fakes:
    def __init__(self, monkeypatch):
        self.account = {"user_id": "farmer-1", "phone_number": OLD, "language": "English", "wrong_otp_tries": 0}
        self.others = {"+639170000003": {"user_id": "someone"}}
        self.texted, self.auth_updates, self.sms_updates = [], [], []
        self.subscription = {"subscription_id": 5, "is_active": True, "phone_number": OLD}
        monkeypatch.setattr(users, "get", lambda user_id: self.account)
        monkeypatch.setattr(users, "find_by_phone", lambda phone: self.account if phone == self.account["phone_number"] else self.others.get(phone))
        monkeypatch.setattr(users, "update", lambda user_id, fields: self.account.update(fields))
        monkeypatch.setattr(otp, "text_code", lambda phone, language, user_id: self.texted.append(phone) or "123456")
        monkeypatch.setattr(sms_subscriptions, "latest_for_user", lambda user_id: self.subscription)
        monkeypatch.setattr(sms_subscriptions, "update", lambda sid, fields: self.sms_updates.append((sid, fields)))

        class Admin:
            def update_user_by_id(_, user_id, fields):
                self.auth_updates.append(fields)

        class Client:
            class auth:  # noqa: N801
                admin = Admin()

        monkeypatch.setattr(settings, "get_client", lambda: Client())


@pytest.fixture
def fakes(monkeypatch):
    main.app.dependency_overrides[get_current_user] = lambda: FARMER
    yield Fakes(monkeypatch)
    main.app.dependency_overrides.clear()


client = TestClient(main.app)


def test_code_goes_to_the_new_number_then_the_account_moves(fakes):
    body = client.post("/settings/phone/send-code", json={"phone_number": "0917 000 0002"}).json()
    assert body["sent_to"] == NEW and fakes.texted == [NEW]
    assert fakes.account["phone_number"] == OLD  # not moved until the code is right

    body = client.post("/settings/phone/verify", json={"phone_number": NEW, "code": "123456"}).json()
    assert body == {"phone_number": NEW, "sms_moved": True}
    assert fakes.account["phone_number"] == NEW and fakes.account["otp_code"] is None
    assert fakes.auth_updates == [{"phone": NEW, "phone_confirm": True}]
    assert fakes.sms_updates == [(5, {"phone_number": NEW})]


def test_sms_to_another_number_stays(fakes):
    fakes.subscription = {"subscription_id": 5, "is_active": True, "phone_number": "+639179999999"}  # a parent's phone
    client.post("/settings/phone/send-code", json={"phone_number": NEW})
    assert client.post("/settings/phone/verify", json={"phone_number": NEW, "code": "123456"}).json()["sms_moved"] is False
    assert fakes.sms_updates == []


def test_invalid_same_or_taken_numbers_are_refused(fakes):
    assert client.post("/settings/phone/send-code", json={"phone_number": "12345"}).json()["detail"]["code"] == "invalid_phone"
    assert client.post("/settings/phone/send-code", json={"phone_number": OLD}).json()["detail"]["code"] == "same_number"
    taken = client.post("/settings/phone/send-code", json={"phone_number": "+639170000003"})
    assert taken.status_code == 409 and taken.json()["detail"]["code"] == "number_taken"
    assert fakes.texted == []


def test_60_seconds_between_codes(fakes):
    client.post("/settings/phone/send-code", json={"phone_number": NEW})
    again = client.post("/settings/phone/send-code", json={"phone_number": NEW})
    assert again.status_code == 429 and fakes.texted == [NEW]


def test_wrong_codes_lock_after_5(fakes):
    client.post("/settings/phone/send-code", json={"phone_number": NEW})
    for left in (4, 3, 2, 1):
        wrong = client.post("/settings/phone/verify", json={"phone_number": NEW, "code": "000000"}).json()["detail"]
        assert wrong["code"] == "wrong_code" and wrong["tries_left"] == left
    locked = client.post("/settings/phone/verify", json={"phone_number": NEW, "code": "000000"})
    assert locked.status_code == 423
    # Even the right code waits until the lock is over.
    assert client.post("/settings/phone/verify", json={"phone_number": NEW, "code": "123456"}).status_code == 423
    assert fakes.account["phone_number"] == OLD


def test_expired_code_is_wrong(fakes):
    client.post("/settings/phone/send-code", json={"phone_number": NEW})
    fakes.account["otp_expires_at"] = (otp.now() - timedelta(seconds=1)).isoformat()
    assert client.post("/settings/phone/verify", json={"phone_number": NEW, "code": "123456"}).json()["detail"]["code"] == "wrong_code"
