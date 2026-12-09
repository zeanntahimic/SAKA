"""User Account Management Subsystem: Quick Tour Function (UC15, Lucid page 51; "Quick Tour" states
Not Seen -> Showing Step -> Ending -> Seen -> Replaying).

The steps and their texts live in the app (they point at the app's own screens). The backend only keeps
whether the account's tour was seen (users.tour_seen), so it does not start again on another phone:
  * POST /tour/seen    the farmer or admin finished or skipped their tour (Skip also counts as seen).
A guest's tour is remembered on the phone only ("once per device"). The Master Admin has no tour.
When the Master Admin verifies an admin, tour_seen goes back to false (business/admin_accounts.py),
so the admin tour starts at the first log in after approval, even for a farmer who saw the farmer tour.
Replaying from Settings > Help changes nothing here.
"""

from fastapi import APIRouter, Depends

from access import FARMER, CurrentUser, require
from data import users

router = APIRouter(prefix="/tour", tags=["UC15 Quick Tour"])


@router.post("/seen", status_code=204)
def mark_seen(user: CurrentUser = Depends(require(FARMER))):
    """markSeen(): farmers and admins (admins also get farmer features)."""
    users.update(user.user_id, {"tour_seen": True})
