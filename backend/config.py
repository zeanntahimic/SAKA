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

# AI Planning Connector (UC8). Optional: without a key that AI service is skipped.
# Order: Qwen (Alibaba), then a free OpenRouter model (Nemotron 3 Ultra since 8 Dec 2026), then Gemma on Google.
# Qwen comes from Alibaba Cloud Model Studio (8 Dec 2026: OpenRouter's free Qwen was withdrawn);
# ALIBABA_URL depends on the region the key was made in (default: Singapore / international).
ALIBABA_API_KEY = os.getenv("ALIBABA_API_KEY", "")
ALIBABA_MODEL = os.getenv("ALIBABA_MODEL") or "qwen-plus"
ALIBABA_URL = os.getenv("ALIBABA_URL") or "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions"
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL") or "nvidia/nemotron-3-ultra-550b-a55b:free"
GOOGLE_AI_API_KEY = os.getenv("GOOGLE_AI_API_KEY", "")
GOOGLE_AI_MODEL = os.getenv("GOOGLE_AI_MODEL") or "gemma-4-31b-it"

# Demo mode for the showcase (business/demo.py): simulated weather and "send now" buttons for admins.
# Off unless DEMO_MODE=true; when off, the demo routes and screen do not exist.
DEMO_MODE = os.getenv("DEMO_MODE", "false").strip().lower() == "true"

# SMSGate webhook for STOP replies (business/sms_alerts.py, POST /sms/incoming?token=...): a long random
# text only SAKA and the webhook know. Empty = STOP replies are not accepted.
SMS_WEBHOOK_TOKEN = os.getenv("SMS_WEBHOOK_TOKEN", "")

# Everything in SAKA runs on Philippine time (CLAUDE.md section 3).
TIME_ZONE = "Asia/Manila"
