"""Data Access Layer for table D17 harvest_reminders."""

from datetime import date

from data.supabase_client import get_client

SCHEDULED = "Scheduled"


def replace_for_entry(entry_id: int, reminders: list[dict]) -> None:
    """Drop the entry's reminders that were not sent yet, then save the new ones."""
    client = get_client()
    client.table("harvest_reminders").delete().eq("entry_id", entry_id).eq("status", SCHEDULED).execute()
    if reminders:
        client.table("harvest_reminders").insert(reminders).execute()


def due_on(day: date) -> list[dict]:
    """Reminders due by `day` (today's, and any missed earlier), with their My Crops entry, crop names and owner."""
    return (
        get_client()
        .table("harvest_reminders")
        .select(
            "reminder_id, reminder_type, send_date, "
            "my_crops(entry_id, user_id, estimated_harvest_date, crops(name_english, name_cebuano))"
        )
        .lte("send_date", day.isoformat())
        .eq("status", SCHEDULED)
        .execute()
        .data
    )


def set_status(reminder_ids: list[int], status: str) -> None:
    if reminder_ids:
        get_client().table("harvest_reminders").update({"status": status}).in_("reminder_id", reminder_ids).execute()
