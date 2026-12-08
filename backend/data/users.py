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


def ids_for_farmer_features() -> list[str]:
    """Farmers and admins (admins also use farmer features): who gets a "New Crop Alert!"."""
    rows = get_client().table("users").select("user_id").in_("role", ["farmer", "admin"]).execute().data
    return [row["user_id"] for row in rows]


def active_admin_ids() -> list[str]:
    rows = get_client().table("users").select("user_id").eq("role", "admin").eq("admin_status", "Active").execute().data
    return [row["user_id"] for row in rows]


def display_name(user_id: str) -> str:
    rows = get_client().table("users").select("first_name, last_name").eq("user_id", user_id).limit(1).execute().data
    if not rows:
        return "An admin"
    name = " ".join(part for part in (rows[0].get("first_name"), rows[0].get("last_name")) if part)
    return name or "An admin"


def farm_locations_in_use() -> list[str]:
    """Every location (psgc_code) where at least one farmer or admin lives: the places the alerts check."""
    rows = (
        get_client().table("users").select("psgc_code").in_("role", ["farmer", "admin"]).not_.is_("psgc_code", "null").execute().data
    )
    return sorted({row["psgc_code"] for row in rows})


def ids_in_location(psgc_code: str) -> list[str]:
    """Farmers and admins whose location is this city/municipality (who get its storm and season alerts)."""
    rows = (
        get_client().table("users").select("user_id").in_("role", ["farmer", "admin"]).eq("psgc_code", psgc_code).execute().data
    )
    return [row["user_id"] for row in rows]


def master_admin_ids() -> list[str]:
    rows = get_client().table("users").select("user_id").eq("role", "master_admin").execute().data
    return [row["user_id"] for row in rows]


def get(user_id: str) -> dict | None:
    rows = get_client().table("users").select("*").eq("user_id", user_id).limit(1).execute().data
    return rows[0] if rows else None


def delete_account(user_id: str) -> None:
    """Delete the login (Supabase Auth). The users row and every row that belongs to it go with it
    (on delete cascade); usage_events have no user id, so the anonymous totals stay."""
    get_client().auth.admin.delete_user(user_id)


def count_by_location() -> dict[str, int]:
    """How many farmers and admins have each location (psgc_code). Totals only, for statistics (UC16)."""
    counts: dict[str, int] = {}
    for code in _column_in_pages("users", "psgc_code", roles=("farmer", "admin")):
        if code:
            counts[code] = counts.get(code, 0) + 1
    return counts


def _column_in_pages(table: str, column: str, roles: tuple[str, ...]) -> list:
    values: list = []
    while True:
        page = (
            get_client().table(table).select(column).in_("role", list(roles))
            .order("user_id").range(len(values), len(values) + 999).execute().data
        )
        values.extend(row[column] for row in page)
        if len(page) < 1000:
            return values
