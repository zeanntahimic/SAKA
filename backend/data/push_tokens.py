"""Data Access Layer for table push_tokens (added 6 Dec 2026; not in the Lab 12 ERD, see the migration)."""

from data.supabase_client import get_client


def save(user_id: str, token: str) -> None:
    """Remember this phone for this user (a phone that changes user moves to the new user)."""
    get_client().table("push_tokens").upsert({"user_id": user_id, "token": token}, on_conflict="token").execute()


def remove(token: str, user_id: str | None = None) -> None:
    """Forget a phone (only if it belongs to `user_id`, when given)."""
    query = get_client().table("push_tokens").delete().eq("token", token)
    if user_id:
        query = query.eq("user_id", user_id)
    query.execute()


def for_user(user_id: str) -> list[str]:
    rows = get_client().table("push_tokens").select("token").eq("user_id", user_id).execute().data
    return [row["token"] for row in rows]
