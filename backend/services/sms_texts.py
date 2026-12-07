"""SMS texts in English and Cebu-Bisaya (backend/i18n/sms.en.json, sms.ceb.json).

    text("ceb", "allClear", place="Talisay")  ->  "SAKA: Normal na ang panahon sa Talisay."

Language names: 'en' / 'ceb' (sms_subscriptions.language); the account values 'English' /
'Cebu-Bisaya' are accepted too. Anything else is English.
"""

import json
from datetime import date
from functools import cache
from pathlib import Path

FOLDER = Path(__file__).parent.parent / "i18n"
EN, CEB = "en", "ceb"


def language_code(language: str | None) -> str:
    return CEB if (language or "").strip().lower() in ("ceb", "cebu-bisaya", "cebuano") else EN


@cache
def _texts(language: str) -> dict:
    return json.loads((FOLDER / f"sms.{language}.json").read_text(encoding="utf-8"))


def text(language: str | None, key: str, **values) -> str:
    template = _texts(language_code(language))[key]
    for name, value in values.items():
        template = template.replace("{{" + name + "}}", str(value))
    return template


def short_date(language: str | None, day: date) -> str:
    """"Dec 12" / "Dis 12"."""
    return f"{_texts(language_code(language))['months'][day.month - 1]} {day.day}"


def crop_name(crop: dict | None, language: str | None) -> str:
    """The crop's name in the subscriber's language (Cebuano name, else English)."""
    crop = crop or {}
    if language_code(language) == CEB and crop.get("name_cebuano"):
        return crop["name_cebuano"]
    return crop.get("name_english") or "?"


def name_list(names: list[str], language: str | None, most: int = 3) -> str:
    """Up to three names: "Okra", "Okra and Pechay", "Okra, Pechay and Corn" (the text says "see the app for more")."""
    names = list(dict.fromkeys(names))[:most]
    if len(names) <= 1:
        return "".join(names)
    return f"{', '.join(names[:-1])} {text(language, 'and')} {names[-1]}"
