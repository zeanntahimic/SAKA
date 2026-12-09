"""SMS (UC10 and the SMS copies): the SMS Service, subscriptions, copies, retries and admin tools.

httpx is always faked: these tests never send a real SMS (tests/conftest.py also forces SMS_MODE=mock
unless a test switches to local or cloud with a fake gateway).
"""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from business import sms_alerts
from business import notifications as notifications_business
from data import notifications, sms_subscriptions, users
from services import clock, sms, sms_texts, weather_rules

NOW = datetime(2026, 12, 8, 9, 0, tzinfo=clock.MANILA)
CLOUD_URL = "https://api.sms-gate.app/3rdparty/v1"
LOCAL_URL = "http://192.168.1.50:8080"
ADMIN = CurrentUser(user_id="admin-1", role="admin", admin_status="Active", psgc_code="0730600000", language="English")
FARMER = CurrentUser(user_id="farmer-1", role="farmer", admin_status=None, psgc_code="0730600000", language="English")


class FakeGateway:
    """Stands in for httpx: records every call and answers from a list (last answer repeats)."""

    def __init__(self, monkeypatch, *answers):
        self.calls: list[dict] = []
        self.answers = list(answers) or [httpx.Response(202, json={"id": "gw-1", "state": "Pending"})]
        monkeypatch.setattr(httpx, "request", self.request)
        monkeypatch.setattr(httpx, "get", lambda url, **kw: self.request("GET", url, **kw))

    def request(self, method, url, json=None, auth=None, timeout=None):
        self.calls.append({"method": method, "url": url, "json": json, "auth": auth, "timeout": timeout})
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.setenv("SMS_MODE", "cloud")
    monkeypatch.setenv("SMS_CLOUD_URL", CLOUD_URL)
    monkeypatch.setenv("SMS_CLOUD_USER", "cloud-user")
    monkeypatch.setenv("SMS_CLOUD_PASS", "cloud-pass")
    monkeypatch.setattr(clock, "now", lambda: NOW)


@pytest.fixture
def local(monkeypatch):
    monkeypatch.setenv("SMS_MODE", "local")
    monkeypatch.setenv("SMS_LOCAL_URL", LOCAL_URL + "/")
    monkeypatch.setenv("SMS_LOCAL_USER", "sms")
    monkeypatch.setenv("SMS_LOCAL_PASS", "local-pass")
    monkeypatch.setattr(clock, "now", lambda: NOW)


TEXT = sms.with_stop_line("SAKA: hello", "en")
REAL_ACTIVE_FOR_USERS = sms_subscriptions.active_for_users  # taken before conftest replaces it


# --- Phone numbers -----------------------------------------------------------------------------------


@pytest.mark.parametrize("typed", ["09171234567", "9171234567", "639171234567", "+63 917 123 4567", "0917-123-4567"])
def test_numbers_become_e164(typed):
    assert sms.to_e164(typed) == "+639171234567"


@pytest.mark.parametrize("typed", ["+639XXXXXXXXX", "09XX1234567", "12345", "0917123456", "+6391712345678", "", "0817 123 4567"])
def test_placeholders_and_wrong_numbers_are_refused(typed):
    with pytest.raises(sms.InvalidPhone):
        sms.to_e164(typed)


def test_invalid_number_is_saved_as_failed_and_not_sent(cloud, monkeypatch):
    gateway = FakeGateway(monkeypatch)
    row = sms.send_sms("+639XXXXXXXXX", TEXT, "test")
    assert row["status"] == "failed" and gateway.calls == []
    assert row["next_try_at"] is None


def test_the_password_is_never_printed(cloud):
    assert "cloud-pass" not in repr(sms.settings())


# --- Modes ---------------------------------------------------------------------------------------------


def test_mock_mode_sends_nothing(monkeypatch, no_real_sms):
    gateway = FakeGateway(monkeypatch)
    row = sms.send_sms("09171234567", TEXT, "storm alert", user_id="u1")
    assert row["status"] == "mocked" and row["mode"] == "mock"
    assert gateway.calls == []
    assert no_real_sms.rows[0]["phone_number"] == "+639171234567"


def test_unknown_mode_falls_back_to_mock(monkeypatch):
    monkeypatch.setenv("SMS_MODE", "pigeon")
    assert sms.settings().mode == "mock"


def test_cloud_mode_posts_to_the_cloud_url(cloud, monkeypatch):
    gateway = FakeGateway(monkeypatch)
    row = sms.send_sms("09171234567", TEXT, "test")
    call = gateway.calls[0]
    assert call["method"] == "POST" and call["url"] == f"{CLOUD_URL}/message"
    assert call["auth"] == ("cloud-user", "cloud-pass") and call["timeout"] == 10
    assert call["json"]["phoneNumbers"] == ["+639171234567"]
    assert call["json"]["textMessage"]["text"] == TEXT
    assert row["status"] == "pending" and row["gateway_message_id"] == "gw-1" and row["mode"] == "cloud"


def test_cloud_mode_uses_the_default_url_when_empty(cloud, monkeypatch):
    monkeypatch.setenv("SMS_CLOUD_URL", "")
    assert sms.settings().url == CLOUD_URL


def test_local_mode_posts_to_the_phone(local, monkeypatch):
    gateway = FakeGateway(monkeypatch)
    sms.send_sms("09171234567", TEXT, "test")
    assert gateway.calls[0]["url"] == f"{LOCAL_URL}/message"
    assert gateway.calls[0]["auth"] == ("sms", "local-pass")


def test_missing_password_is_a_clear_error(cloud, monkeypatch):
    monkeypatch.setenv("SMS_CLOUD_PASS", "")
    gateway = FakeGateway(monkeypatch)
    row = sms.send_sms("09171234567", TEXT, "storm alert")
    assert row["status"] == "failed" and "missing in .env" in row["error"] and gateway.calls == []


# --- Gateway answers and quick retries --------------------------------------------------------------


def test_401_is_not_retried_and_says_check_env(cloud, monkeypatch, caplog):
    gateway = FakeGateway(monkeypatch, httpx.Response(401, json={"message": "Unauthorized"}))
    row = sms.send_sms("09171234567", TEXT, "storm alert")
    assert len(gateway.calls) == 1
    assert row["status"] == "failed" and row["error"] == "SMS gateway auth failed, check .env"
    assert "SMS gateway auth failed, check .env" in caplog.text
    assert "cloud-pass" not in caplog.text


def test_other_4xx_is_not_retried(cloud, monkeypatch):
    gateway = FakeGateway(monkeypatch, httpx.Response(400, json={"message": "bad phone"}))
    row = sms.send_sms("09171234567", TEXT, "storm alert")
    assert len(gateway.calls) == 1 and row["status"] == "failed"


def test_network_errors_are_retried_twice_then_work(cloud, monkeypatch):
    gateway = FakeGateway(
        monkeypatch,
        httpx.ConnectError("down"),
        httpx.ReadTimeout("slow"),
        httpx.Response(202, json={"id": "gw-9", "state": "Pending"}),
    )
    row = sms.send_sms("09171234567", TEXT, "storm alert")
    assert len(gateway.calls) == 3
    assert row["status"] == "pending" and row["gateway_message_id"] == "gw-9"


def test_5xx_three_times_fails_with_a_30_minute_retry(cloud, monkeypatch):
    gateway = FakeGateway(monkeypatch, httpx.Response(503))
    row = sms.send_sms("09171234567", TEXT, "storm alert")
    assert len(gateway.calls) == 3  # 1 + 2 quick retries
    assert row["status"] == "failed"
    assert row["next_try_at"] == (NOW + timedelta(minutes=30)).isoformat()


def test_connection_hint_for_cloud_and_local(cloud, monkeypatch, caplog):
    FakeGateway(monkeypatch, httpx.ConnectError("down"))
    row = sms.send_sms("09171234567", TEXT, "storm alert")
    assert "SMSGate's Cloud server is on" in row["error"]
    monkeypatch.setenv("SMS_MODE", "local")
    monkeypatch.setenv("SMS_LOCAL_URL", LOCAL_URL)
    monkeypatch.setenv("SMS_LOCAL_USER", "sms")
    monkeypatch.setenv("SMS_LOCAL_PASS", "pw")
    row = sms.send_sms("09171234567", TEXT, "storm alert")
    assert "SMS_LOCAL_URL" in row["error"]


def test_30_minute_retries_stop_after_3_tries(cloud, monkeypatch):
    FakeGateway(monkeypatch, httpx.Response(503))
    row = sms.send_sms("09171234567", TEXT, "storm alert", user_id="u1")
    assert sms.retry_due(NOW) == []  # not due yet
    later = NOW + timedelta(minutes=30)
    monkeypatch.setattr(clock, "now", lambda: later)
    (second,) = sms.retry_due(later)
    assert second["tries"] == 2 and second["status"] == "failed" and second["next_try_at"]
    latest = later + timedelta(minutes=30)
    monkeypatch.setattr(clock, "now", lambda: latest)
    (third,) = sms.retry_due(latest)
    assert third["tries"] == 3 and third["next_try_at"] is None  # no 4th try
    assert sms.retry_due(latest + timedelta(hours=1)) == []
    assert row["sms_id"] == third["sms_id"]


def test_a_retry_that_works(cloud, monkeypatch):
    gateway = FakeGateway(monkeypatch, *[httpx.Response(503)] * 3, httpx.Response(202, json={"id": "gw-2", "state": "Sent"}))
    sms.send_sms("09171234567", TEXT, "storm alert")
    (row,) = sms.retry_due(NOW + timedelta(minutes=31))
    assert row["status"] == "sent" and row["gateway_message_id"] == "gw-2" and row["tries"] == 2
    assert len(gateway.calls) == 4


def test_test_texts_are_never_retried(cloud, monkeypatch):
    FakeGateway(monkeypatch, httpx.Response(503))
    row = sms.send_sms("09171234567", TEXT, sms.TEST)
    assert row["status"] == "failed" and row["next_try_at"] is None


def test_many_texts_wait_between_them(cloud, monkeypatch):
    monkeypatch.setenv("SMS_SEND_DELAY_SECONDS", "2")
    waits = []
    monkeypatch.setattr(sms.time, "sleep", waits.append)
    FakeGateway(monkeypatch)
    sms.send_many([{"phone": "09171234567", "text": TEXT, "purpose": "x"} for _ in range(3)])
    assert waits == [2.0, 2.0]


# --- Status and health -------------------------------------------------------------------------------


def test_check_status_saves_delivered(cloud, monkeypatch):
    gateway = FakeGateway(monkeypatch, httpx.Response(202, json={"id": "gw-1", "state": "Pending"}))
    sms.send_sms("09171234567", TEXT, "test")
    gateway.answers = [httpx.Response(200, json={"id": "gw-1", "state": "Delivered"})]
    row = sms.check_sms_status("gw-1")
    assert gateway.calls[-1]["method"] == "GET" and gateway.calls[-1]["url"] == f"{CLOUD_URL}/message/gw-1"
    assert row["status"] == "delivered"


def test_check_status_failed_plans_a_retry(cloud, monkeypatch):
    gateway = FakeGateway(monkeypatch)
    sms.send_sms("09171234567", TEXT, "storm alert")
    gateway.answers = [httpx.Response(200, json={"id": "gw-1", "state": "Failed"})]
    row = sms.check_sms_status("gw-1")
    assert row["status"] == "failed" and row["next_try_at"]


def test_check_status_unknown_id():
    assert sms.check_sms_status("nope") is None


def test_health_local_asks_the_phone(local, monkeypatch):
    gateway = FakeGateway(monkeypatch, httpx.Response(200, json={"status": "pass"}))
    assert sms.gateway_health() == {"mode": "local", "ok": True, "detail": "Gateway phone answered: pass"}
    assert gateway.calls[0]["url"] == f"{LOCAL_URL}/health"


def test_health_local_phone_unreachable(local, monkeypatch):
    FakeGateway(monkeypatch, httpx.ConnectError("down"))
    health = sms.gateway_health()
    assert health["ok"] is False and "SMS_LOCAL_URL" in health["detail"]


def test_health_cloud_and_mock_do_not_call(cloud, monkeypatch):
    gateway = FakeGateway(monkeypatch)
    assert sms.gateway_health()["mode"] == "cloud"
    monkeypatch.setenv("SMS_MODE", "mock")
    assert sms.gateway_health()["mode"] == "mock"
    assert gateway.calls == []


# --- STOP line and 160 characters ---------------------------------------------------------------------


@pytest.mark.parametrize("language,stop", [("en", "Reply STOP to stop"), ("ceb", "Tubaga og STOP aron mohunong")])
def test_every_text_ends_with_the_stop_line(language, stop):
    text = sms.with_stop_line(sms_texts.text(language, "allClear", place="Talisay"), language)
    assert text.endswith(" " + stop) and "STOP" in text and len(text) <= 160


@pytest.mark.parametrize("language", ["en", "ceb"])
def test_too_long_is_shortened_never_split(language):
    text = sms.with_stop_line("SAKA: " + "Pechay: protect your crop, " * 10, language)
    assert len(text) <= 160
    assert text == f"{sms_texts.text(language, 'tooLong')} {sms_texts.text(language, 'stopLine')}"


def test_body_limit_is_136_or_less():
    body = "x" * 136
    assert sms.with_stop_line(body, "en") == body + " Reply STOP to stop"
    assert sms.with_stop_line("x" * 137, "en").startswith("SAKA:")
    # The team's Cebuano STOP line is longer, so less room is left before it.
    assert len(sms.with_stop_line("x" * 131, "ceb")) == 160


def test_non_gsm_characters_are_replaced():
    assert sms.with_stop_line("SAKA: 30°C – hot “today”", "en") == 'SAKA: 30 degC - hot "today" Reply STOP to stop'


def test_texts_over_160_are_refused():
    with pytest.raises(ValueError):
        sms.send_sms("09171234567", "x" * 161, "test")


@pytest.mark.parametrize("language", ["en", "ceb"])
def test_every_sms_text_fits_with_ordinary_values(language):
    values = {"crop": "Ampalaya", "crops": "Okra, Pechay and Tomato", "place": "City of Talisay", "advice": "Plant with care",
              "check": "Planting check", "result": "Moderately Recommended", "days": 2, "date": "Dec 12", "planted": "Oct 1",
              "today": "Okra", "later": "Pechay"}
    data = json.loads((Path(sms_texts.FOLDER) / f"sms.{language}.json").read_text(encoding="utf-8"))
    for key, template in data.items():
        if key.startswith("_") or not isinstance(template, str) or not template.startswith("SAKA"):
            continue
        body = sms_texts.text(language, key, **values)
        assert sms.sms_length(body) <= 160 - len(data["stopLine"]) - 1, key
        assert sms.to_gsm7(body) == body, key


# --- Subscribers and copies ----------------------------------------------------------------------------


class FakeTable:
    """A tiny stand-in for the Supabase query builder: select / in_ / eq / execute over rows."""

    def __init__(self, rows):
        self.rows = rows

    def table(self, name):
        query = FakeTable(list(self.rows))
        return query

    def select(self, *args):
        return self

    def in_(self, column, values):
        self.rows = [row for row in self.rows if row[column] in values]
        return self

    def eq(self, column, value):
        self.rows = [row for row in self.rows if row[column] == value]
        return self

    def execute(self):
        return type("Result", (), {"data": self.rows})()


def subscription(user_id, phone, active=True, language="en", **types):
    return {"subscription_id": hash(user_id) % 1000, "user_id": user_id, "phone_number": phone, "is_active": active,
            "language": language, "weather_alerts": types.get("weather_alerts", True),
            "planting_season_updates": types.get("planting_season_updates", True), "harvest_reminders": types.get("harvest_reminders", True)}


@pytest.fixture
def subscribers(monkeypatch):
    """Real active_for_users over fake rows: an active English one, an active Cebuano one, an inactive one,
    and one that turned weather alerts off."""
    rows = [
        subscription("en-user", "+639171111111"),
        subscription("ceb-user", "+639172222222", language="ceb"),
        subscription("gone-user", "+639173333333", active=False),
        subscription("no-weather", "+639174444444", weather_alerts=False),
    ]
    monkeypatch.setattr(sms_subscriptions, "active_for_users", REAL_ACTIVE_FOR_USERS)  # undo conftest's stub
    monkeypatch.setattr(sms_subscriptions, "get_client", lambda: FakeTable(rows))
    return rows


def sent_to(table):
    return {row["phone_number"]: row["message"] for row in table.rows}


def test_inactive_subscribers_and_other_types_get_no_text(subscribers, no_real_sms):
    everyone = ["en-user", "ceb-user", "gone-user", "no-weather", "not-subscribed"]
    assert sms_alerts.all_clear_copies("Talisay", everyone) == 2
    texts = sent_to(no_real_sms)
    assert set(texts) == {"+639171111111", "+639172222222"}
    assert texts["+639171111111"] == "SAKA: The weather in Talisay is back to normal. Reply STOP to stop"
    assert texts["+639172222222"] == "SAKA: Normal na ang panahon sa Talisay. Tubaga og STOP aron mohunong"


def test_storm_alert_has_per_crop_advice_and_advisory_for_others(subscribers, no_real_sms):
    pechay = {"name_english": "Pechay", "name_cebuano": "Petsay"}
    okra = {"name_english": "Okra", "name_cebuano": "Okra"}
    sms_alerts.storm_alert_copies("Talisay", {
        "en-user": [(pechay, weather_rules.HARVEST_EARLY), (okra, weather_rules.PROTECT_CROP)],
        "ceb-user": [(pechay, weather_rules.PROTECT_CROP)],
    })
    sms_alerts.storm_advisory_copies("Talisay", ["no-weather", "gone-user"])
    texts = sent_to(no_real_sms)
    assert texts["+639171111111"] == (
        "SAKA: Storm alert in Talisay. Pechay: harvest early if mature, Okra: protect your crop. "
        "Open the app for details. Reply STOP to stop"
    )
    assert "Petsay: panalipdi ang imong tanom" in texts["+639172222222"]
    assert len(texts) == 2  # the advisory users either turned weather texts off or unsubscribed


def test_storm_advisory_says_not_to_plant(subscribers, no_real_sms):
    sms_alerts.storm_advisory_copies("Talisay", ["en-user"])
    assert sent_to(no_real_sms)["+639171111111"] == (
        "SAKA: Storm expected in Talisay. Planting is not recommended for now. Reply STOP to stop"
    )


def test_season_text_is_about_the_season_then_the_weather(subscribers, no_real_sms):
    crops = [{"name_english": name, "name_cebuano": name} for name in ("Okra", "Pechay", "Tomato", "Squash")]
    sms_alerts.season_copies(crops, "Caution", ["en-user"])
    assert sent_to(no_real_sms)["+639171111111"] == (
        "SAKA: Planting season starts for Okra, Pechay and Tomato. Plant with care. See the app for more. Reply STOP to stop"
    )


TODAY = date(2026, 12, 8)
OKRA = {"name_english": "Okra", "name_cebuano": "Okra"}
CORN = {"name_english": "White corn", "name_cebuano": "Puting mais"}


def test_harvest_reminder_wording():
    assert sms_alerts.harvest_reminder_text({0: [OKRA]}, TODAY, "en") == "SAKA: Okra is ready to harvest today."
    assert sms_alerts.harvest_reminder_text({3: [OKRA]}, TODAY, "en") == "SAKA: Okra will be ready to harvest in 3 days."
    assert sms_alerts.harvest_reminder_text({2: [OKRA]}, TODAY, "en") == "SAKA: Okra will be ready to harvest in 2 days (Dec 10)."
    assert sms_alerts.harvest_reminder_text({0: [OKRA, CORN]}, TODAY, "en") == (
        "SAKA: Okra and White corn are ready to harvest. See the app for more."
    )
    mixed = sms_alerts.harvest_reminder_text({0: [OKRA], 3: [CORN]}, TODAY, "ceb")
    assert mixed == "SAKA: Maani na karon: Okra. Sunod nga maani: Puting mais. Tan-awa ang app."


def test_a_far_harvest_is_never_harvest_now(subscribers, no_real_sms):
    entry = {"planting_date": "2026-12-01", "estimated_harvest_date": "2027-02-15"}
    sms_alerts.harvest_check_copy("en-user", entry, OKRA, weather_rules.NOT_RECOMMENDED_YET)
    text = sent_to(no_real_sms)["+639171111111"]
    assert text == "SAKA: Harvest check for Okra (planted Dec 1): Not Recommended yet. Harvest date: Feb 15. Reply STOP to stop"
    assert "now" not in text.lower()


def test_planting_check_copy(subscribers, no_real_sms):
    sms_alerts.planting_check_copy("ceb-user", OKRA, "Moderately Recommended")
    assert sent_to(no_real_sms)["+639172222222"] == (
        "SAKA: Pagsusi sa pagtanom sa Okra: Medyo Girekomenda. Tubaga og STOP aron mohunong"
    )


def test_gateway_trouble_never_stops_the_alerts(subscribers, monkeypatch):
    monkeypatch.setattr(sms, "send_many", lambda texts: (_ for _ in ()).throw(RuntimeError("boom")))
    assert sms_alerts.all_clear_copies("Talisay", ["en-user"]) == 0


# --- After 3 failed tries: push + banner -------------------------------------------------------------


def test_user_is_told_once_after_3_failed_tries(cloud, monkeypatch, no_real_sms):
    FakeGateway(monkeypatch, httpx.Response(503))
    told = []
    monkeypatch.setattr(notifications, "exists", lambda user_id, kind, source_type, source_id, since: any(t[1] == source_id for t in told))
    monkeypatch.setattr(sms_alerts, "notify", lambda user_id, **kw: told.append((user_id, kw["source_id"], kw)) or {})
    sms.send_sms("09171234567", TEXT, "storm alert", user_id="u1")
    for minutes in (30, 60):
        later = NOW + timedelta(minutes=minutes)
        monkeypatch.setattr(clock, "now", lambda later=later: later)
        sms_alerts.run_sms_job()
    assert len(told) == 1
    user_id, _, details = told[0]
    assert user_id == "u1" and details["notification_type"] == "sms failure" and details["setting"] is None
    assert details["message"].startswith("We couldn't text you this alert.")
    sms_alerts.run_sms_job()
    assert len(told) == 1


# --- Routes ---------------------------------------------------------------------------------------------

client = TestClient(main.app)


@pytest.fixture
def as_user(monkeypatch):
    def login(user):
        main.app.dependency_overrides[get_current_user] = lambda: user

    monkeypatch.setattr(users, "get", lambda user_id: {"user_id": user_id, "phone_number": "+639179999999"})
    monkeypatch.setattr(sms_subscriptions, "waiting_for_code", lambda user_id: None)
    yield login
    main.app.dependency_overrides.clear()


def test_admin_sends_a_test_sms_and_reads_its_state(as_user, cloud, monkeypatch):
    as_user(ADMIN)
    gateway = FakeGateway(monkeypatch)
    answer = client.post("/admin/sms/test", json={})
    assert answer.status_code == 200
    body = answer.json()
    assert body["status"] == "pending" and body["mode"] == "cloud" and body["phone_number"] == "+63917****999"
    assert body["message"] == "SAKA test message. SMS alerts are working. Reply STOP to stop"
    assert gateway.calls[0]["json"]["phoneNumbers"] == ["+639179999999"]

    gateway.answers = [httpx.Response(200, json={"id": "gw-1", "state": "Delivered"})]
    status = client.get(f"/admin/sms/status/{body['sms_id']}").json()
    assert status["status"] == "delivered"
    assert client.get("/admin/sms/status/999").status_code == 404


def test_admin_test_sms_refuses_a_placeholder_number(as_user, cloud, monkeypatch):
    as_user(ADMIN)
    gateway = FakeGateway(monkeypatch)
    answer = client.post("/admin/sms/test", json={"phone_number": "+639XXXXXXXXX"})
    assert answer.status_code == 400 and gateway.calls == []


def test_admin_tools_are_for_admins_only(as_user):
    as_user(FARMER)
    assert client.post("/admin/sms/test", json={}).status_code == 403
    assert client.get("/admin/sms/health").status_code == 403
    as_user(ADMIN)
    assert client.get("/admin/sms/health").json()["mode"] == "mock"


def test_farmer_subscribes_and_unsubscribes(as_user, monkeypatch):
    as_user(FARMER)
    saved = {}
    monkeypatch.setattr(sms_subscriptions, "active_for_phone", lambda phone: None)
    monkeypatch.setattr(
        sms_subscriptions, "subscribe",
        lambda user_id, phone, language, psgc: saved.update(user_id=user_id, phone_number=phone, language=language, is_active=True,
                                                            weather_alerts=True, planting_season_updates=True, harvest_reminders=True) or saved,
    )
    monkeypatch.setattr(sms_subscriptions, "unsubscribe", lambda user_id: saved.update(is_active=False))
    answer = client.post("/sms/subscribe")
    assert answer.status_code == 200 and answer.json()["subscribed"] is True
    assert saved["phone_number"] == "+639179999999" and saved["language"] == "en"
    assert client.post("/sms/unsubscribe").status_code == 204 and saved["is_active"] is False


def test_a_number_subscribed_by_someone_else(as_user, monkeypatch):
    as_user(FARMER)
    monkeypatch.setattr(sms_subscriptions, "active_for_phone", lambda phone: {"user_id": "someone-else"})
    answer = client.post("/sms/subscribe")
    assert answer.status_code == 409 and answer.json()["detail"]["message"] == "This number is already subscribed."


def test_brackets_are_kept_and_count_twice():
    assert sms.to_gsm7("[DEMO] SAKA") == "[DEMO] SAKA"
    assert sms.sms_length("[DEMO]") == 8
    assert sms.with_stop_line("[" + "x" * 135, "en").startswith("SAKA:")  # 136 characters, but "[" counts twice: 137


def test_admin_picks_an_account_without_seeing_its_number(as_user, cloud, monkeypatch):
    as_user(ADMIN)
    friend = {"user_id": "friend", "phone_number": "+639951234571", "role": "farmer", "first_name": None, "last_name": None}
    monkeypatch.setattr(users, "newest_accounts", lambda limit=50: [friend])
    monkeypatch.setattr(users, "get", lambda user_id: friend if user_id == "friend" else None)
    listed = client.get("/admin/sms/recipients").json()
    assert listed == [{"user_id": "friend", "phone_number": "+63995****571", "role": "farmer", "name": None, "is_me": False}]

    gateway = FakeGateway(monkeypatch)
    answer = client.post("/admin/sms/test", json={"user_id": "friend"})
    assert answer.status_code == 200 and answer.json()["phone_number"] == "+63995****571"
    assert gateway.calls[0]["json"]["phoneNumbers"] == ["+639951234571"]
    assert client.post("/admin/sms/test", json={"user_id": "nobody"}).status_code == 404


def test_account_list_is_for_admins_only(as_user):
    as_user(FARMER)
    assert client.get("/admin/sms/recipients").status_code == 403
