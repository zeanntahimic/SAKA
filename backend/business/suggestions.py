"""Crop Information Management Subsystem: Crop Suggestions Function (UC7, CLAUDE.md "Suggest a Crop").

Rules:
  * A logged-in farmer (or an admin using farmer features) suggests a crop: name required, notes optional.
  * The name is checked against every crop's English, Filipino and Cebu-Bisaya names and local names
    (any letter case). Already in SAKA -> the crop is shown instead (hidden: "not available right now").
  * Team decision 8 Dec 2026 (wireframe wf_12, "Suggested by N farmers"): several farmers may suggest the
    same crop. Each farmer gets their own row; admins see the rows with the same name as one request.
    The same farmer suggesting the same crop again -> "This crop has already been suggested."
  * The first suggestion of a crop tells every Active admin (admin_new_suggestions).
  * Approve: "Approve and add" opens the Add Crop form; the request becomes Approved only when the crop is
    saved (business/crops.py calls approve()). Every farmer who suggested it gets a push that opens the crop.
  * Reject (optional reason): every farmer is told; the app shows a pop-up at their next app open (even if
    suggestion_results is off) until they tap "Noted!", and then their row is deleted (acknowledge).
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from access import ADMIN, FARMER, CurrentUser, require
from business.notifications import notify
from data import crop_suggestions, crops, users
from services import clock, push_texts

router = APIRouter(prefix="/suggestions", tags=["crop suggestions"])

PENDING, APPROVED, REJECTED = "Pending", "Approved", "Rejected"
MAX_NAME, MAX_NOTES, MAX_REASON = 80, 300, 300


def name_key(name: str) -> str:
    """The same crop name however it is typed: "  KADYOS " and "kadyos" give "kadyos"."""
    return " ".join(name.split()).lower()


def tidy(text: str | None) -> str | None:
    text = " ".join((text or "").split())
    return text or None


def matching_crop(name: str) -> dict | None:
    """The crop that already has this name (English, Filipino, Cebu-Bisaya or a local name), if any."""
    key = name_key(name)
    for crop in crops.names():
        names = [crop["name_english"], crop["name_filipino"], crop["name_cebuano"], *(crop.get("local_names") or [])]
        if any(other and name_key(other) == key for other in names):
            return crop
    return None


# --- farmer -----------------------------------------------------------------------------------


class SuggestionInput(BaseModel):
    crop_name: str = ""
    notes: str | None = None


@router.post("")
def suggest_crop(body: SuggestionInput, farmer: CurrentUser = Depends(require(FARMER))):
    """A farmer suggests a crop that is missing from SAKA."""
    name, notes = tidy(body.crop_name), tidy(body.notes)
    if not name:
        raise HTTPException(status_code=400, detail={"code": "name_required", "message": "Please enter a crop name."})
    if len(name) > MAX_NAME or (notes and len(notes) > MAX_NOTES):
        raise HTTPException(status_code=400, detail={"code": "too_long", "message": "Please use a shorter text."})

    crop = matching_crop(name)
    if crop is not None:
        hidden = bool(crop.get("is_hidden"))
        raise HTTPException(
            status_code=409,
            detail={
                "code": "crop_hidden" if hidden else "crop_exists",
                "message": "This crop is not available right now." if hidden else "This crop is already in SAKA.",
                "crop_id": crop["crop_id"],
            },
        )

    key = name_key(name)
    rows = crop_suggestions.all_rows()
    if any(row["farmer_id"] == farmer.user_id and name_key(row["crop_name"]) == key for row in rows):
        raise HTTPException(
            status_code=409, detail={"code": "already_suggested", "message": "This crop has already been suggested."}
        )
    first = not any(row["status"] == PENDING and name_key(row["crop_name"]) == key for row in rows)

    saved = crop_suggestions.add(
        {"farmer_id": farmer.user_id, "crop_name": name, "notes": notes, "status": PENDING,
         "submitted_at": clock.now().isoformat()}
    )
    if first:
        for admin_id in users.active_admin_ids():
            if admin_id != farmer.user_id:
                notify(admin_id, "new suggestion", "admin_new_suggestions", "New crop suggestion",
                       f"A farmer suggested a new crop: {name}.",
                       open_target="/admin/requests", source_type="crop_suggestions", source_id=saved["suggestion_id"],
                       ceb=push_texts.pair("newSuggestion", crop=name))
    return {"suggestion": saved}


@router.post("/{suggestion_id}/acknowledge", status_code=204)
def acknowledge_rejection(suggestion_id: int, farmer: CurrentUser = Depends(require(FARMER))):
    """The farmer tapped "Noted!" on the rejected-suggestion pop-up: the suggestion is deleted."""
    row = crop_suggestions.get(suggestion_id)
    if row is None or row["farmer_id"] != farmer.user_id or row["status"] != REJECTED:
        raise HTTPException(status_code=404, detail={"code": "suggestion_not_found", "message": "This suggestion was not found."})
    crop_suggestions.delete(suggestion_id)


# --- admin ------------------------------------------------------------------------------------


def group(rows: list[dict]) -> list[dict]:
    """Rows with the same status and crop name become one request, oldest first."""
    requests: dict[tuple, dict] = {}
    for row in sorted(rows, key=lambda row: row["submitted_at"]):
        found = requests.setdefault(
            (row["status"], name_key(row["crop_name"])),
            {
                "crop_name": row["crop_name"],  # as the first farmer typed it
                "status": row["status"],
                "suggestion_ids": [],
                "farmers": 0,
                "first_submitted_at": row["submitted_at"],
                "last_submitted_at": row["submitted_at"],
                "notes": [],
                "rejection_reason": row.get("rejection_reason"),
                "crop_id": row.get("crop_id"),
            },
        )
        found["suggestion_ids"].append(row["suggestion_id"])
        found["farmers"] += 1
        found["last_submitted_at"] = row["submitted_at"]
        if row.get("notes"):
            found["notes"].append(row["notes"])
    return list(requests.values())


@router.get("/requests")
def crop_requests(admin: CurrentUser = Depends(require(ADMIN))):
    """Admin's Crop Requests page (wf_12): Pending and Reviewed tabs."""
    requests = group(crop_suggestions.all_rows())
    pending = [request for request in requests if request["status"] == PENDING]
    reviewed = [request for request in requests if request["status"] != PENDING]
    reviewed.sort(key=lambda request: request["last_submitted_at"], reverse=True)
    return {"pending": pending, "reviewed": reviewed}


def pending_rows(suggestion_ids: list[int]) -> list[dict]:
    """The rows of one request; stops if they are gone or another admin already reviewed them."""
    rows = crop_suggestions.get_many(suggestion_ids)
    if not suggestion_ids or len(rows) != len(set(suggestion_ids)) or any(row["status"] != PENDING for row in rows):
        raise HTTPException(
            status_code=409,
            detail={"code": "already_reviewed", "message": "This suggestion was already reviewed by another admin."},
        )
    return rows


class RejectInput(BaseModel):
    suggestion_ids: list[int]
    reason: str | None = None


@router.post("/reject")
def reject(body: RejectInput, admin: CurrentUser = Depends(require(ADMIN))):
    """Admin rejects a request (optional reason). Every farmer who suggested it is told."""
    reason = tidy(body.reason)
    if reason and len(reason) > MAX_REASON:
        raise HTTPException(status_code=400, detail={"code": "too_long", "message": "Please use a shorter text."})
    rows = pending_rows(body.suggestion_ids)
    crop_suggestions.update_many(
        [row["suggestion_id"] for row in rows],
        {"status": REJECTED, "rejection_reason": reason, "reviewed_by": admin.user_id},
    )
    for row in rows:
        message = f"Your suggested crop {row['crop_name']} was not approved."
        message_ceb = push_texts.text("suggestion.rejected", crop=row["crop_name"])
        if reason:
            message += f" Reason: {reason}"
            message_ceb += " " + push_texts.text("suggestion.reason", reason=reason)
        notify(row["farmer_id"], "suggestion result", "suggestion_results", "Crop suggestion", message,
               open_target="/farmer/home/suggest", source_type="crop_suggestions", source_id=row["suggestion_id"],
               ceb=(push_texts.text("suggestion.title"), message_ceb))
    return {"rejected": len(rows)}


def check_can_approve(suggestion_ids: list[int]) -> list[dict]:
    """Called by business/crops.py before it saves a crop added through "Approve and add"."""
    return pending_rows(suggestion_ids)


def approve(rows: list[dict], crop: dict, admin: CurrentUser) -> None:
    """The crop from "Approve and add" was saved: the request is Approved and its farmers are told."""
    crop_suggestions.update_many(
        [row["suggestion_id"] for row in rows],
        {"status": APPROVED, "crop_id": crop["crop_id"], "reviewed_by": admin.user_id},
    )
    for row in rows:
        notify(row["farmer_id"], "suggestion result", "suggestion_results", "Crop suggestion",
               f"Your suggested crop {crop['name_english']} was added. Tap to see it.",
               open_target=f"/farmer/crops/{crop['crop_id']}", source_type="crops", source_id=crop["crop_id"],
               ceb=(push_texts.text("suggestion.title"), push_texts.text("suggestion.approved", crop=push_texts.name(crop))))
