"""SAKA's own login codes (services/otp.py): made by the backend, texted through SMSGate, checked here.
Supabase test numbers keep Supabase's fixed code. No real SMS and no Supabase: everything is faked."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from supabase_auth.errors import AuthApiError

from services import otp, sms, sms_texts

PHONE = "+639951234571"
NOW = datetime(2026, 12, 8, 10, 0, tzinfo=timezone.utc)


# --- rules --------------------------------------------------------------------------------------


def test_code_is_six_digits():
    for _ in range(200):
        code = otp.make_code()
        assert len(code) == 6 and code.isdigit()


def test_hash_is_not_the_code_and_depends_on_the_number():
    assert otp.code_hash(PHONE, "123456") != "123456"
    assert otp.code_hash(PHONE, "123456") != otp.code_hash("+639170000000", "123456")


def test_right_code_only_within_5_minutes():
    saved = otp.code_hash(PHONE, "048213")
    expires = NOW + otp.CODE_LIFETIME
    assert otp.is_right_code(saved, expires, PHONE, "048213", NOW)
    assert otp.is_right_code(saved, expires, PHONE, " 048213 ", NOW)
    assert not otp.is_right_code(saved, expires, PHONE, "048214", NOW)
    assert not otp.is_right_code(saved, expires, PHONE, "048213", expires)
    assert not otp.is_right_code(None, expires, PHONE, "048213", NOW)


def test_resend_wait_is_60_seconds():
    expires = NOW + otp.CODE_LIFETIME  # sent at NOW
    assert otp.resend_wait_left(expires, NOW) == 60
    assert otp.resend_wait_left(expires, NOW + timedelta(seconds=59)) == 1
    assert otp.resend_wait_left(expires, NOW + timedelta(seconds=60)) == 0
    assert otp.resend_wait_left(None, NOW) == 0


def test_login_code_text_fits_one_sms_in_both_languages():
    for language in ("English", "Cebu-Bisaya"):
        text = sms_texts.text(language, "loginCode", code="048213")
        assert "048213" in text
        assert sms.sms_length(text) <= sms.SMS_LIMIT


def test_saved_copy_hides_the_code():
    assert sms.hide_code("Your SAKA code is 048213. It works") == "Your SAKA code is ******. It works"


# --- sending ------------------------------------------------------------------------------------


class FakeAuth:
    """Supabase's auth for one test: `supabase_error` = what sign_in_with_otp answers."""

    def __init__(self, supabase_error=None):
        self.supabase_error = supabase_error
        self.confirmed: list[str] = []
        self.password: str | None = None

    def sign_in_with_otp(self, _):
        if self.supabase_error:
            raise AuthApiError("Error sending confirmation OTP to provider", 500, self.supabase_error)

    def sign_in_with_password(self, credentials):
        assert credentials == {"phone": PHONE, "password": self.password}
        return SimpleNamespace(session=SimpleNamespace(access_token="access", refresh_token="refresh"))

    def update_user_by_id(self, user_id, fields):
        assert fields["phone_confirm"] is True
        self.confirmed.append(user_id)
        self.password = fields["password"]


@pytest.fixture
def world(monkeypatch):
    user = {"user_id": "u1", "phone_number": PHONE, "language": "English", "otp_code": None, "otp_expires_at": None}
    auth = FakeAuth(supabase_error="sms_send_failed")
    clock = {"now": NOW}
    monkeypatch.setattr(otp.users, "find_by_phone", lambda phone: user if phone == PHONE else None)
    monkeypatch.setattr(otp.users, "update", lambda user_id, fields: user.update(fields))
    monkeypatch.setattr(otp, "_one_time_auth_client", lambda: auth)
    monkeypatch.setattr(otp, "get_client", lambda: SimpleNamespace(auth=SimpleNamespace(admin=auth)))
    monkeypatch.setattr(otp, "now", lambda: clock["now"])
    sent: list[dict] = []

    def fake_send(phone, text, purpose, **extra):
        sent.append({"phone": phone, "text": text, "purpose": purpose})
        return {"status": "pending"}

    monkeypatch.setattr(sms, "send_sms", fake_send)
    monkeypatch.setenv("SMS_MODE", "cloud")
    return SimpleNamespace(user=user, auth=auth, sent=sent, clock=clock)


def code_in(text: str) -> str:
    return next(word for word in text.replace(".", " ").split() if word.isdigit() and len(word) == 6)


def test_supabase_cannot_text_so_saka_texts_its_own_code(world):
    otp.send_code(PHONE)
    assert len(world.sent) == 1 and world.sent[0]["purpose"] == sms.LOGIN_CODE
    code = code_in(world.sent[0]["text"])
    assert world.user["otp_code"] == otp.code_hash(PHONE, code)  # only the hash is kept
    assert world.user["otp_expires_at"] == (NOW + otp.CODE_LIFETIME).isoformat()


def test_right_code_verifies_the_number_and_logs_in_once(world):
    otp.send_code(PHONE)
    code = code_in(world.sent[0]["text"])
    assert otp.check_code(PHONE, code) == {"access_token": "access", "refresh_token": "refresh"}
    assert world.auth.confirmed == ["u1"]
    assert world.user["otp_code"] is None  # used up


def test_wrong_or_late_code_does_not_log_in(world):
    otp.send_code(PHONE)
    code = code_in(world.sent[0]["text"])
    assert otp.check_code(PHONE, "000000" if code != "000000" else "111111") is None
    world.clock["now"] = NOW + otp.CODE_LIFETIME
    assert otp.check_code(PHONE, code) is None
    assert world.auth.confirmed == []


def test_new_code_only_after_60_seconds(world):
    otp.send_code(PHONE)
    with pytest.raises(otp.OtpError) as error:
        otp.send_code(PHONE)
    assert error.value.code == "resend_too_soon"
    world.clock["now"] = NOW + timedelta(seconds=60)
    otp.send_code(PHONE)
    assert len(world.sent) == 2


def test_gateway_failure_tells_the_user(world, monkeypatch):
    monkeypatch.setattr(sms, "send_sms", lambda *args, **kwargs: {"status": sms.FAILED})
    with pytest.raises(otp.OtpError) as error:
        otp.send_code(PHONE)
    assert error.value.code == "sms_failed"
    assert world.user["otp_code"] is None


def test_mock_mode_cannot_deliver_a_code(world, monkeypatch):
    monkeypatch.setenv("SMS_MODE", "mock")
    with pytest.raises(otp.OtpError) as error:
        otp.send_code(PHONE)
    assert error.value.code == "sms_failed"
    assert world.sent == []


def test_supabase_test_number_uses_no_load_and_forgets_old_code(world):
    world.user.update({"otp_code": "old", "otp_expires_at": (NOW + otp.CODE_LIFETIME).isoformat()})
    world.auth.supabase_error = None  # Supabase accepted: a test number
    otp.send_code(PHONE)
    assert world.sent == []
    assert world.user["otp_code"] is None


def test_other_supabase_errors_are_not_hidden(world):
    world.auth.supabase_error = "over_sms_send_rate_limit"
    with pytest.raises(otp.OtpError) as error:
        otp.send_code(PHONE)
    assert error.value.code == "resend_too_soon"
    assert world.sent == []


def test_login_code_is_never_retried_or_reported():
    row = {"purpose": sms.LOGIN_CODE, "tries": 1}
    assert sms.next_try(row, NOW) is None


def test_send_sms_hides_the_code_in_the_saved_copy(no_real_sms):
    sms.send_sms(PHONE, "Your SAKA code is 048213.", sms.LOGIN_CODE, user_id="u1")
    assert no_real_sms.rows[-1]["message"] == "Your SAKA code is ******."
