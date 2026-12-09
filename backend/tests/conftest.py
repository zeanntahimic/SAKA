"""Shared test setup: no test may ever send a real SMS or read real SMS subscriptions.

For every test: SMS_MODE=mock, sms_messages is an in-memory list, and nobody is subscribed
(tests that need subscribers or the gateway set them up themselves, with httpx faked).
"""

import pytest

from data import sms_messages, sms_subscriptions
from services import sms


class FakeSmsTable:
    def __init__(self):
        self.rows: list[dict] = []

    def add(self, row):
        saved = {**row, "sms_id": len(self.rows) + 1}
        saved.setdefault("next_try_at", None)
        saved.setdefault("gateway_message_id", None)
        self.rows.append(saved)
        return saved

    def update(self, sms_id, fields):
        row = self.get(sms_id)
        row.update(fields)
        return row

    def get(self, sms_id):
        return next((row for row in self.rows if row["sms_id"] == sms_id), None)

    def find_by_gateway_id(self, gateway_id):
        return next((row for row in self.rows if row.get("gateway_message_id") == gateway_id), None)

    def due_for_retry(self, now_iso):
        return [r for r in self.rows if r["status"] == "failed" and r.get("next_try_at") and r["next_try_at"] <= now_iso]

    def waiting_for_state(self, since_iso):
        return [r for r in self.rows if r["status"] in ("pending", "sent") and r.get("gateway_message_id")]

    def given_up(self, since_iso):
        return [r for r in self.rows if r["status"] == "failed" and not r.get("next_try_at") and r.get("user_id") and r.get("purpose") not in ("test", "login code", "stop reply")]


@pytest.fixture(autouse=True)
def no_real_sms(monkeypatch):
    monkeypatch.setenv("SMS_MODE", "mock")
    monkeypatch.setenv("SMS_SEND_DELAY_SECONDS", "0")
    monkeypatch.setattr(sms, "QUICK_RETRY_WAIT_SECONDS", 0)
    table = FakeSmsTable()
    for name in ("add", "update", "get", "find_by_gateway_id", "due_for_retry", "waiting_for_state", "given_up"):
        monkeypatch.setattr(sms_messages, name, getattr(table, name))
    monkeypatch.setattr(sms_subscriptions, "active_for_users", lambda user_ids, sms_type: {})
    monkeypatch.setattr(sms_subscriptions, "follow_account", lambda user_id, fields: None)
    return table


@pytest.fixture(autouse=True)
def english_users(monkeypatch):
    """notify() reads the user's language for Cebuano alerts: English unless a test says otherwise."""
    from business import notifications

    monkeypatch.setattr(notifications, "user_language", lambda user_id: "English")
