"""Data Access Layer for table D1 users."""

from data.supabase_client import get_client


def find_by_phone(phone_number: str) -> dict | None:
    rows = get_client().table("users").select("*").eq("phone_number", phone_number).limit(1).execute().data
    return rows[0] if rows else None


def create_farmer(user_id: str, phone_number: str, psgc_code: str, language: str) -> None:
    get_client().table("users").insert(
        {
            "user_id": user_id,
            "phone_number": phone_number,
            "role": "farmer",
            "psgc_code": psgc_code,
            "language": language,
            "terms_accepted": True,
        }
    ).execute()


def update(user_id: str, fields: dict) -> None:
    get_client().table("users").update(fields).eq("user_id", user_id).execute()
