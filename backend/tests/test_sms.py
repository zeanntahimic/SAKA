"""SMS Service: number format, choosing the sender, and the SMS Gate calls (no real phone needed)."""

import httpx
import pytest

from services import sms


def test_to_e164_accepts_common_philippine_formats():
    for raw in ["09171234567", "9171234567", "+639171234567", "639171234567", "0917 123 4567"]:
        assert sms.to_e164(raw) == "+639171234567"


def test_to_e164_rejects_non_mobile_numbers():
    with pytest.raises(ValueError):
        sms.to_e164("032 123 4567")


def test_mock_is_the_default(monkeypatch):
    monkeypatch.delenv("SMS_PROVIDER", raising=False)
    assert sms.get_sms_service().name == "mock"


def test_smsgate_without_settings_falls_back_to_mock(monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER", "smsgate")
    monkeypatch.delenv("SMS_GATE_URL", raising=False)
    assert sms.get_sms_service().name == "mock"


def test_smsgate_is_used_when_set(monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER", "smsgate")
    monkeypatch.setenv("SMS_GATE_URL", "http://192.168.1.50:8080/")
    monkeypatch.setenv("SMS_GATE_USERNAME", "sms")
    monkeypatch.setenv("SMS_GATE_PASSWORD", "pw")
    service = sms.get_sms_service()
    assert service.name == "smsgate"
    assert service.base_url == "http://192.168.1.50:8080"


def test_smsgate_send_posts_text_and_number(monkeypatch):
    seen = {}

    def fake_post(url, json, auth, timeout):
        seen.update(url=url, json=json, auth=auth)
        return httpx.Response(202, json={"id": "abc123", "state": "Pending"})

    monkeypatch.setattr(sms.httpx, "post", fake_post)
    result = sms.SmsGateService("http://phone:8080", "sms", "pw").send("09171234567", "Hello")
    assert result.ok and result.gateway_id == "abc123" and result.state == "Pending"
    assert seen["url"] == "http://phone:8080/message"
    assert seen["json"]["textMessage"] == {"text": "Hello"}
    assert seen["json"]["phoneNumbers"] == ["+639171234567"]
    assert seen["auth"] == ("sms", "pw")


def test_smsgate_wrong_password(monkeypatch):
    monkeypatch.setattr(sms.httpx, "post", lambda *a, **k: httpx.Response(401))
    result = sms.SmsGateService("http://phone:8080", "sms", "bad").send("09171234567", "Hello")
    assert not result.ok and "password" in result.error


def test_smsgate_phone_unreachable(monkeypatch):
    def unreachable(*a, **k):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(sms.httpx, "post", unreachable)
    result = sms.SmsGateService("http://phone:8080", "sms", "pw").send("09171234567", "Hello")
    assert not result.ok and "Could not reach" in result.error


def test_smsgate_bad_number_is_not_sent(monkeypatch):
    monkeypatch.setattr(sms.httpx, "post", lambda *a, **k: pytest.fail("should not call the gateway"))
    result = sms.SmsGateService("http://phone:8080", "sms", "pw").send("12345", "Hello")
    assert not result.ok
