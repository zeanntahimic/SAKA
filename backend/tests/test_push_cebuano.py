"""Push notifications and Alerts in the user's language (added 9 Dec 2026): Cebu-Bisaya users get the
Cebuano title and message (services/push_texts.py, i18n/push.ceb.json), everyone else the English."""

import re
from datetime import date, datetime
from pathlib import Path

from business import harvest_notifications, notifications, storm_alerts
from data import notification_settings
from data import notifications as notifications_table
from services import clock, push, push_texts

PECHAY = {"name_english": "Pechay", "name_cebuano": "Petsay"}
CORN = {"name_english": "Corn", "name_cebuano": "Mais"}


def test_cebuano_user_gets_the_cebuano_pair(monkeypatch):
    saved, pushed = [], []
    monkeypatch.setattr(notification_settings, "is_on", lambda user_id, setting: True)
    monkeypatch.setattr(notifications_table, "add", lambda row: saved.append(row) or row)
    monkeypatch.setattr(push, "send", lambda user_id, title, message, target: pushed.append((title, message)))
    monkeypatch.setattr(notifications, "user_language", lambda user_id: "Cebu-Bisaya" if user_id == "ceb-user" else "English")
    for user_id in ("ceb-user", "en-user"):
        notifications.notify(user_id, "new crop", "new_crop_alerts", "New Crop Alert!", "New Crop Alert! Pechay is now in SAKA.",
                             ceb=push_texts.pair("newCrop", crop=push_texts.name(PECHAY)))
    assert [row["message"] for row in saved] == ["Bag-ong Tanom! Anaa na ang Petsay sa SAKA.", "New Crop Alert! Pechay is now in SAKA."]
    assert pushed[0][0] == "Bag-ong Tanom!" and pushed[1][0] == "New Crop Alert!"


def test_harvest_reminder_in_cebuano():
    today = date(2026, 12, 9)
    assert harvest_notifications.reminder_message_ceb({0: [PECHAY]}, today) == "Ang Petsay maani na karong adlawa."
    assert harvest_notifications.reminder_message_ceb({3: [CORN]}, today) == "Ang Mais maani na sulod sa 3 ka adlaw (Dis 12)."
    both = harvest_notifications.reminder_message_ceb({0: [PECHAY], 3: [CORN]}, today)
    assert both == "Maani na karon: Petsay. Sulod sa 3 ka adlaw (Dis 12): Mais."


def test_storm_words_in_cebuano():
    now = datetime(2026, 12, 9, 8, tzinfo=clock.MANILA)
    assert storm_alerts.when_text_ceb(now.replace(hour=20), now) == "karong adlawa"
    assert storm_alerts.when_text_ceb(datetime(2026, 12, 12, 9, tzinfo=clock.MANILA), now) == "sa Dis 12"
    assert set(storm_alerts.CAUSE_KEYS.values()) <= set(push_texts._texts())


def test_every_cebuano_text_the_code_asks_for_exists():
    """A missing key would stop an alert, so check every text("...") / pair("...") in the backend."""
    texts = push_texts._texts()
    asked = set()
    for path in Path(__file__).parent.parent.glob("business/*.py"):
        source = path.read_text(encoding="utf-8")
        asked |= set(re.findall(r'push_texts\.text\("([^"{]+)"', source))
        asked |= {f"{prefix}.{part}" for prefix in re.findall(r'push_texts\.pair\("([^"]+)"', source) for part in ("title", "message")}
    for prefix in ("season.Clear", "season.Caution", "season.Storm", "cropChanged.add", "cropChanged.edit", "cropChanged.hide",
                   "cropChanged.unhide", "cropChanged.delete", "cropChanged.photo", "cropChanged.photoRemoved",
                   "advice.harvestEarly", "advice.protect"):
        asked.add(prefix)
    missing = sorted(key for key in asked if key not in texts)
    assert missing == []
    assert len(asked) > 30
