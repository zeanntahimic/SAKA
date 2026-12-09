"""Data Access Layer for crop photos: the public Supabase Storage bucket "crop-photos" (UC6).
crops.photo holds the file name; the app builds the public address from it (app/src/lib/cropPhoto.ts).
Old files are kept, so the Master Admin's Undo (UC14) can put an earlier photo back."""

from data.supabase_client import get_client

BUCKET = "crop-photos"


def upload(name: str, data: bytes, content_type: str) -> None:
    get_client().storage.from_(BUCKET).upload(name, data, {"content-type": content_type, "upsert": "false"})
