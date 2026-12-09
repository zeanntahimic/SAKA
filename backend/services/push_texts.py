"""Cebuano texts for push notifications and the Alerts screen (backend/i18n/push.ceb.json), added 9 Dec 2026.

Each sender keeps its English title and message where it is and also passes the Cebuano pair
(`ceb=(title, message)`) to notify(), which picks the one for the user's language (business/notifications.py).
Crop names, dates and "and" come from the SMS helpers (services/sms_texts.py), so pushes and texts match.

    text("newCrop.message", crop="Okra")  ->  "Bag-ong Tanom! Anaa na ang Okra sa SAKA."
"""

import json
from datetime import date
from functools import cache
from pathlib import Path

from services import sms_texts

CEB = sms_texts.CEB


@cache
def _texts() -> dict:
    return json.loads((Path(__file__).parent.parent / "i18n" / "push.ceb.json").read_text(encoding="utf-8"))


def text(key: str, **values) -> str:
    template = _texts()[key]
    for name, value in values.items():
        template = template.replace("{{" + name + "}}", str(value))
    return template


def name(crop: dict | None) -> str:
    """The crop's Cebuano name (English if it has none)."""
    return sms_texts.crop_name(crop, CEB) if crop else "imong tanom"


def names(crops: list[dict], most: int = 99) -> str:
    """"Okra, Petsay ug Mais"."""
    return sms_texts.name_list([name(crop) for crop in crops], CEB, most=most)


def short_date(day: date) -> str:
    return sms_texts.short_date(CEB, day)


def pair(prefix: str, **values) -> tuple[str, str]:
    """(title, message) from "<prefix>.title" and "<prefix>.message"."""
    return text(f"{prefix}.title"), text(f"{prefix}.message", **values)
