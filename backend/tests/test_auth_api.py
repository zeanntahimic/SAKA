"""Tests for the UC1 sign-up / log in API, with a pretend database and a pretend Supabase Auth,
so no real text messages are sent."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import main
from business import auth
from services import otp

PHONE = "+639171234567"
RIGHT_CODE = "123456"


class Fake:
    """Stands in for the database tables and Supabase Auth."""

    def __init__(self):
        self.users = {}  # phone -> row
        self.verified = set()  # user ids whose phone is verified
        self.codes_sent = []
        self.pending_sms = {}  # user_id -> phone
        self.active_sms = set()

    def install(self, monkeypatch):
        monkeypatch.setattr(auth.locations, "exists", lambda code: code == "0702250000")
        monkeypatch.setattr(auth.users, "find_by_phone", lambda phone: self.users.get(phone))
        monkeypatch.setattr(auth.users, "create_farmer", self.create_farmer)
        monkeypatch.setattr(auth.users, "update", self.update)
        monkeypatch.setattr(auth.notification_settings, "create_defaults", lambda user_id: None)
        monkeypatch.setattr(auth.sms_subscriptions, "replace_pending", self.replace_pending)
        monkeypatch.setattr(auth.sms_subscriptions, "activate_pending", self.activate_pending)
        monkeypatch.setattr(otp, "ensure_auth_user", lambda phone: f"id-{phone}")
        monkeypatch.setattr(otp, "is_phone_verified", lambda user_id: user_id in self.verified)
        monkeypatch.setattr(otp, "send_code", self.codes_sent.append)
        monkeypatch.setattr(otp, "check_code", self.check_code)

    def create_farmer(self, user_id, phone, psgc_code, language):
        self.users[phone] = {"user_id": user_id, "phone_number": phone, "psgc_code": psgc_code,
                             "wrong_otp_tries": 0, "locked_until": None}

    def update(self, user_id, fields):
        for row in self.users.values():
            if row["user_id"] == user_id:
                row.update(fields)

    def replace_pending(self, user_id, phone, language="en", psgc_code=None):
        self.pending_sms.pop(user_id, None)
        if phone:
            self.pending_sms[user_id] = phone

    def activate_pending(self, user_id):
        if self.pending_sms.pop(user_id, None):
            self.active_sms.add(user_id)

    def check_code(self, phone, code):
        if code != RIGHT_CODE:
            return None
        self.verified.add(self.users[phone]["user_id"])
        return {"access_token": "access", "refresh_token": "refresh"}


@pytest.fixture
def fake(monkeypatch):
    f = Fake()
    f.install(monkeypatch)
    return f


@pytest.fixture
def api():
    return TestClient(main.app)


def sign_up(api, **changes):
    body = {"phone_number": "0917 123 4567", "psgc_code": "0702250000", "sms_alerts": True,
            "terms_accepted": True, **changes}
    return api.post("/auth/sign-up", json=body)


def test_sign_up_sends_a_code_and_right_code_logs_in(api, fake):
    response = sign_up(api)
    assert response.status_code == 200
    assert fake.codes_sent == [PHONE]

    response = api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": RIGHT_CODE})
    assert response.status_code == 200
    assert response.json() == {"access_token": "access", "refresh_token": "refresh"}
    assert f"id-{PHONE}" in fake.active_sms  # "Send me SMS alerts" became active, no second code


def test_sign_up_needs_terms_and_location_and_valid_number(api, fake):
    assert sign_up(api, terms_accepted=False).json()["detail"]["code"] == "terms_required"
    assert sign_up(api, psgc_code="0000000000").json()["detail"]["code"] == "location_required"
    assert sign_up(api, phone_number="12345").json()["detail"]["code"] == "invalid_phone"
    assert fake.codes_sent == []


def test_sign_up_with_an_existing_account_is_refused(api, fake):
    sign_up(api)
    api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": RIGHT_CODE})
    response = sign_up(api)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "has_account"


def test_log_in_with_unknown_number_says_sign_up(api, fake):
    response = api.post("/auth/request-otp", json={"phone_number": PHONE})
    assert response.status_code == 404
    assert response.json()["detail"]["message"] == "This number has no account. Please sign up."


def test_unfinished_sign_up_cannot_log_in_but_can_resend(api, fake):
    sign_up(api)
    assert api.post("/auth/request-otp", json={"phone_number": PHONE}).status_code == 404
    response = api.post("/auth/request-otp", json={"phone_number": PHONE, "purpose": "signup"})
    assert response.status_code == 200


def test_five_wrong_codes_lock_for_15_minutes(api, fake):
    sign_up(api)
    for tries_left in [4, 3, 2, 1]:
        response = api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": "000000"})
        assert response.status_code == 400
        assert response.json()["detail"]["tries_left"] == tries_left

    response = api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": "000000"})
    assert response.status_code == 423
    assert response.json()["detail"]["code"] == "locked"

    # Even the right code is refused while locked, and no new code is sent.
    assert api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": RIGHT_CODE}).status_code == 423
    assert api.post("/auth/request-otp", json={"phone_number": PHONE, "purpose": "signup"}).status_code == 423


def test_lock_lifts_after_15_minutes(api, fake, monkeypatch):
    sign_up(api)
    for _ in range(5):
        api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": "000000"})
    later = otp.now() + timedelta(minutes=15, seconds=1)
    monkeypatch.setattr(otp, "now", lambda: later)
    response = api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": RIGHT_CODE})
    assert response.status_code == 200
    assert fake.users[PHONE]["wrong_otp_tries"] == 0


def test_right_code_resets_the_wrong_try_count(api, fake):
    sign_up(api)
    api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": "000000"})
    assert fake.users[PHONE]["wrong_otp_tries"] == 1
    api.post("/auth/verify-otp", json={"phone_number": PHONE, "code": RIGHT_CODE})
    assert fake.users[PHONE]["wrong_otp_tries"] == 0
