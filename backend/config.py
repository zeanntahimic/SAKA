"""Reads the backend settings from backend/.env (never hard-code keys)."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")


def _required(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is missing. Copy .env.example to .env and fill it in.")
    return value


SUPABASE_URL = _required("SUPABASE_URL")
SUPABASE_SECRET_KEY = _required("SUPABASE_SECRET_KEY")
# Used only for one-time Supabase Auth calls (sending and checking phone codes).
SUPABASE_PUBLISHABLE_KEY = _required("SUPABASE_PUBLISHABLE_KEY")

# Everything in SAKA runs on Philippine time (CLAUDE.md section 3).
TIME_ZONE = "Asia/Manila"
