"""Usage Statistics Subsystem: Usage Recording Function (UC16, used by UC2 and UC3 for now).

Records what farmers do with crops, never who did it (CLAUDE.md section 5, "Usage statistics"):
only the crop, the city/municipality (psgc_code) and the date. search_text is kept only
for searches that found nothing. Guests may send events too (then psgc_code is empty).
"""

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from access import CurrentUser, optional_current_user
from data import usage_events

router = APIRouter(prefix="/usage", tags=["usage"])

# Event types recorded so far. More are added with their use cases (weather check, planting plan).
CROP_VIEW = "crop view"
SAVE = "save"
SEARCH_NO_RESULTS = "search no results"
# Recorded by the backend itself (business/my_crops.py and others), not sent by the app:
ADD_TO_MY_CROPS = "add to My Crops"
HARVESTED = "harvested"
REMOVED = "removed"
AUTO_CLEARED = "auto-cleared"
WEATHER_CHECK = "weather check"  # business/weather_recommendation.py
PLANTING_PLAN = "planting plan"  # business/ai_planning.py
CROP_EVENTS = {CROP_VIEW, SAVE}  # events about one crop: crop_id needed, no search text

MAX_SEARCH_TEXT = 60


class UsageEventRequest(BaseModel):
    event_type: Literal["crop view", "save", "search no results"]
    crop_id: int | None = None
    search_text: str | None = None


def clean_event(body: UsageEventRequest, psgc_code: str | None) -> dict | None:
    """Keep only what the privacy rules allow. None = nothing worth saving."""
    if body.event_type in CROP_EVENTS:
        if body.crop_id is None:
            return None
        return {"event_type": body.event_type, "crop_id": body.crop_id, "psgc_code": psgc_code, "search_text": None}
    text = (body.search_text or "").strip().lower()[:MAX_SEARCH_TEXT]
    if not text:
        return None
    return {"event_type": SEARCH_NO_RESULTS, "crop_id": None, "psgc_code": psgc_code, "search_text": text}


@router.post("/events", status_code=204)
def record_event(body: UsageEventRequest, user: CurrentUser | None = Depends(optional_current_user)):
    event = clean_event(body, user.psgc_code if user else None)
    if event:
        usage_events.add(**event)
