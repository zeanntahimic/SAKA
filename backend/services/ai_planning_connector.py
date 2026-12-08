"""Infrastructure Services: AI Planning Connector (UC8, CLAUDE.md section 3 "AI planning").

The only code in SAKA that talks to an AI service. It asks for a planting plan and checks the answer.

Which AI (team decision 7 Dec 2026, both free):
  1. Qwen on Alibaba Cloud Model Studio (ALIBABA_API_KEY, ALIBABA_MODEL, ALIBABA_URL in backend/.env)
     is tried first. Added 8 Dec 2026, when OpenRouter stopped offering Qwen for free.
  2. A free model on OpenRouter (OPENROUTER_API_KEY, OPENROUTER_MODEL): NVIDIA Nemotron 3 Ultra since
     8 Dec 2026 (the free Qwen there was withdrawn). Slow: about 40-75 s per plan in the 8 Dec test.
  3. Gemma on Google AI Studio (GOOGLE_AI_API_KEY, GOOGLE_AI_MODEL) is the last backup, used when both
     fail: no internet, the free limit is used up, or the answer is not a usable plan.
A service without a key in .env is skipped. If every service fails, AiUnavailable is raised and the
farmer sees "Plan could not be generated. Please try again."

All services understand the same "chat completions" request (the OpenAI format), so no extra
library is needed: httpx (already used for Open-Meteo) sends it.

The AI must answer with JSON only:
    {"summary": "...", "planting_date": "YYYY-MM-DD",
     "steps": [{"date": "YYYY-MM-DD", "title": "...", "detail": "..."}, ...]}
The expected harvest date is not asked from the AI: business/ai_planning.py computes it as
planting_date + days_to_harvest, so it always matches My Crops.
"""

import json
import logging
import re
from dataclasses import dataclass
from datetime import date, timedelta

import httpx

import config

log = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
GOOGLE_AI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
TIMEOUT_SECONDS = 90  # free models can be slow (one took 61 s in the 8 Dec test)
LATEST_PLANTING_DAYS = 30  # the plan may say "wait", but planting must start within 30 days
MIN_STEPS, MAX_STEPS = 3, 8


class AiUnavailable(Exception):
    """No AI service gave a usable plan (no key, no internet, limit reached, or a bad answer)."""


@dataclass
class AiService:
    name: str
    url: str
    api_key: str
    model: str


def services() -> list[AiService]:
    """The AI services to try, in order. Read each time so a changed .env needs only a restart."""
    candidates = [
        AiService("Qwen (Alibaba Cloud)", config.ALIBABA_URL, config.ALIBABA_API_KEY, config.ALIBABA_MODEL),
        AiService("OpenRouter", OPENROUTER_URL, config.OPENROUTER_API_KEY, config.OPENROUTER_MODEL),
        AiService("Gemma (Google AI Studio)", GOOGLE_AI_URL, config.GOOGLE_AI_API_KEY, config.GOOGLE_AI_MODEL),
    ]
    return [service for service in candidates if service.api_key]


SYSTEM_PROMPT = (
    "You help smallholder farmers in Cebu, Philippines plan their planting. "
    "Write in simple, short English sentences a farmer can follow. "
    "Answer with one JSON object only, no other text."
)


def build_prompt(crop: dict, today: date, days: list[dict], weather_level: str) -> str:
    """The request text: crop data, today's date and the 7-day forecast (CLAUDE.md: best_season,
    days_to_harvest and the forecast for the farm location)."""
    lines = [
        f"Crop: {crop['name_english']}",
        f"Best season: {crop['best_season']}",
        f"Days from planting to harvest: {crop['days_to_harvest']}",
    ]
    if crop.get("ideal_temp_min") is not None and crop.get("ideal_temp_max") is not None:
        lines.append(f"Ideal temperature: {crop['ideal_temp_min']} to {crop['ideal_temp_max']} °C")
    if crop.get("max_rainfall") is not None:
        lines.append(f"Most rain the crop likes: {crop['max_rainfall']} mm per day")
    lines.append(f"Today: {today.isoformat()}")
    lines.append(f"Weather level for the next 7 days (SAKA rules): {weather_level}")
    lines.append("Forecast by day:")
    for day in days:
        lines.append(
            f"- {day['date']}: {day['temp_min']}-{day['temp_max']} °C, rain {day['rain_total']} mm, "
            f"strongest wind {day['wind_max']} km/h"
        )
    lines.append(
        "\nMake a planting plan. Choose the best planting date from today to "
        f"{(today + timedelta(days=LATEST_PLANTING_DAYS)).isoformat()}: wait if heavy rain or strong wind is coming. "
        f"Give {MIN_STEPS} to {MAX_STEPS} steps in date order, from preparing the soil to harvest "
        "(for example: prepare the soil, plant, add fertilizer, watch for pests, harvest). "
        "Answer exactly in this JSON shape:\n"
        '{"summary": "one or two sentences: when to plant and why", '
        '"planting_date": "YYYY-MM-DD", '
        '"steps": [{"date": "YYYY-MM-DD", "title": "short step name", "detail": "one short sentence"}]}'
    )
    return "\n".join(lines)


def ask(service: AiService, prompt: str) -> str:
    """One request to one AI service. Raises on any network problem or error status (e.g. 429 = limit reached)."""
    response = httpx.post(
        service.url,
        headers={"Authorization": f"Bearer {service.api_key}"},
        json={
            "model": service.model,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
            "temperature": 0.3,
        },
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"] or ""


def parse_plan(text: str, today: date) -> dict:
    """Turn the AI's answer into a checked plan. Raises ValueError if it is not usable."""
    # Some models "think out loud" first: Qwen in <think>, Gemma 4 in <thought>. Drop that part.
    text = re.sub(r"<(think|thought)>.*?</\1>", "", text, flags=re.DOTALL)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in the answer")
    data = json.loads(text[start : end + 1])

    summary = str(data.get("summary") or "").strip()
    if not summary:
        raise ValueError("no summary")
    planting_date = date.fromisoformat(str(data.get("planting_date")))
    if not today <= planting_date <= today + timedelta(days=LATEST_PLANTING_DAYS):
        raise ValueError(f"planting date {planting_date} is out of range")

    steps = []
    for step in data.get("steps") or []:
        title = str(step.get("title") or "").strip()
        if not title:
            continue
        steps.append(
            {
                "date": date.fromisoformat(str(step.get("date"))).isoformat(),
                "title": title,
                "detail": str(step.get("detail") or "").strip(),
            }
        )
    if not MIN_STEPS <= len(steps) <= MAX_STEPS:
        raise ValueError(f"{len(steps)} steps")
    steps.sort(key=lambda step: step["date"])
    return {"summary": summary, "planting_date": planting_date.isoformat(), "steps": steps}


def generate_plan(crop: dict, today: date, days: list[dict], weather_level: str) -> dict:
    """requestPlan(): try each AI service in order and return the first usable plan."""
    prompt = build_prompt(crop, today, days, weather_level)
    to_try = services()
    if not to_try:
        log.error("No AI service key in backend/.env (OPENROUTER_API_KEY or GOOGLE_AI_API_KEY)")
    for service in to_try:
        try:
            plan = parse_plan(ask(service, prompt), today)
            log.info("Planting plan made by %s (%s)", service.name, service.model)
            return plan
        except Exception as error:  # try the next service instead of failing
            log.warning("%s could not make a plan: %s", service.name, error)
    raise AiUnavailable()
