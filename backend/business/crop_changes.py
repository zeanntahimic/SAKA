"""Crop Information Management Subsystem: the change log and Undo, for the Master Admin (UC14
"Master Admin Views the Change Log and Undoes a Change"; CLAUDE.md section 5 "Master Admin").

  * Change log: newest first; who (admin), what (add / edit / hide / unhide / delete / undo), which
    crop, when; edits show old and new values. Only the Master Admin sees it.
  * Undo (optional reason, the app asks to confirm first):
      add    -> the added crop is removed (refused while it is in a farmer's My Crops)
      edit   -> the crop gets the old details back, photo too (harvest dates recalculated if days_to_harvest changes)
      delete -> the crop comes back with its old id and details (its Saved Crops and plans do not)
      hide / unhide -> reversed
    An undo is itself recorded (action 'undo') and cannot be undone; each change can be undone once.
    Every Active admin is told, with the reason (admin_undone_changes).
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from access import MASTER_ADMIN, CurrentUser, require
from business import crops as crop_rules
from business.notifications import notify
from services import push_texts
from data import change_log, crops, my_crops, users

router = APIRouter(prefix="/master-admin/change-log", tags=["UC14 Master Admin Dashboard"])

RESTORED_FIELDS = (*crop_rules.EDITABLE, "photo", "photo_source")
PAST_TENSE = {"add": "added", "edit": "edited", "hide": "hid", "unhide": "unhid", "delete": "deleted", "undo": "undid a change to"}


def fail(code: str, status: int, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def crop_name(entry: dict, current_names: dict[int, str]) -> str:
    """The crop's English name: from the crop if it still exists, else from the logged details."""
    for details in (entry.get("new_details"), entry.get("old_details")):
        if isinstance(details, dict) and details.get("name_english"):
            return current_names.get(entry["crop_id"], details["name_english"])
    return current_names.get(entry["crop_id"], f"Crop {entry['crop_id']}")


def entry_view(entry: dict, names: dict[str, str], current_names: dict[int, str]) -> dict:
    old, new = entry.get("old_details") or {}, entry.get("new_details") or {}
    if entry["action"] == "edit":  # only the changed fields
        changes = [{"field": field, "old": old.get(field), "new": new.get(field)} for field in new]
    else:
        changes = []
    return {
        "log_id": entry["log_id"],
        "action": entry["action"],
        "crop_id": entry["crop_id"],
        "crop_name": crop_name(entry, current_names),
        "admin_name": names.get(entry.get("admin_id"), "A deleted account"),
        "changed_at": entry["changed_at"],
        "changes": changes,
        "undone": entry.get("undone_by") is not None,
        "undone_by": names.get(entry.get("undone_by")) if entry.get("undone_by") else None,
        "undo_reason": entry.get("undo_reason"),
        "undid_log_id": new.get("undone_log_id") if entry["action"] == "undo" else None,
        "can_undo": entry["action"] != "undo" and entry.get("undone_by") is None,
    }


@router.get("")
def view_change_log(master: CurrentUser = Depends(require(MASTER_ADMIN))):
    entries = change_log.newest()
    people = {entry.get(key) for entry in entries for key in ("admin_id", "undone_by") if entry.get(key)}
    names = users.names_for(sorted(people))
    current_names = {crop["crop_id"]: crop["name_english"] for crop in crops.names()}
    return [entry_view(entry, names, current_names) for entry in entries]


class UndoRequest(BaseModel):
    reason: str | None = None


def existing_crop(crop_id: int) -> dict:
    crop = crops.get(crop_id)
    if crop is None:
        raise fail("crop_gone", 409, "This crop is no longer in the database, so this change cannot be undone.")
    return dict(crop)


def undo_add(entry: dict) -> tuple[dict, None]:
    crop = existing_crop(entry["crop_id"])
    in_use = fail("in_my_crops", 409, "This crop is in a farmer's My Crops, so adding it cannot be undone.")
    if my_crops.for_crop(entry["crop_id"]):
        raise in_use
    try:
        crops.delete(entry["crop_id"])
    except crops.CropInUse:
        raise in_use
    return crop, None


def undo_edit(entry: dict) -> tuple[dict, dict]:
    crop = existing_crop(entry["crop_id"])
    old = {field: value for field, value in (entry.get("old_details") or {}).items() if field in RESTORED_FIELDS}
    if crop_rules.duplicate_names({**{f: None for f in crop_rules.NAME_FIELDS}, **{f: old.get(f) for f in crop_rules.NAME_FIELDS if old.get(f)}},
                                  own_id=entry["crop_id"]):
        raise fail("crop_exists", 409, "Another crop now uses this crop's old name, so this edit cannot be undone.")
    before = {field: crop.get(field) for field in old}
    saved = crops.update(entry["crop_id"], old)
    if "days_to_harvest" in old and crop_rules.normalized(before.get("days_to_harvest")) != crop_rules.normalized(old["days_to_harvest"]):
        crop_rules.recalculate_harvest_dates(saved)
    return before, old


def undo_hide(entry: dict) -> tuple[dict, dict]:
    crop = existing_crop(entry["crop_id"])
    was_hidden = bool((entry.get("old_details") or {}).get("is_hidden"))
    crops.update(entry["crop_id"], {"is_hidden": was_hidden})
    return {"is_hidden": crop["is_hidden"]}, {"is_hidden": was_hidden}


def undo_delete(entry: dict) -> tuple[None, dict]:
    if crops.get(entry["crop_id"]) is not None:
        raise fail("crop_exists", 409, "This crop is already back in the database.")
    old = entry.get("old_details") or {}
    restored = {field: old.get(field) for field in RESTORED_FIELDS if field in old}
    names = {f: restored.get(f) for f in crop_rules.NAME_FIELDS}
    if crop_rules.duplicate_names(names):
        raise fail("crop_exists", 409, "Another crop now uses this crop's name, so it cannot be brought back.")
    saved = crops.add({"crop_id": entry["crop_id"], **restored})
    return None, crop_rules.details(saved)


UNDO = {"add": undo_add, "edit": undo_edit, "hide": undo_hide, "unhide": undo_hide, "delete": undo_delete}


@router.post("/{log_id}/undo")
def undo_change(log_id: int, body: UndoRequest, master: CurrentUser = Depends(require(MASTER_ADMIN))):
    entry = change_log.get(log_id)
    if entry is None:
        raise fail("log_not_found", 404, "This change was not found.")
    if entry["action"] == "undo":
        raise fail("cannot_undo_undo", 409, "An undo cannot be undone.")
    if entry.get("undone_by"):
        raise fail("already_undone", 409, "This change was already undone.")

    name = crop_name(entry, {})
    before, after = UNDO[entry["action"]](entry)
    reason = (body.reason or "").strip() or None
    change_log.mark_undone(log_id, master.user_id, reason)
    change_log.add(
        {
            "admin_id": master.user_id,
            "crop_id": entry["crop_id"],
            "action": "undo",
            "old_details": before,
            "new_details": {**(after or {}), "undone_log_id": log_id, "undone_action": entry["action"]},
            "undo_reason": reason,
        }
    )
    message = f"The Master Admin undid a change: {name} ({PAST_TENSE[entry['action']]})."
    logged = next((d for d in (entry.get("new_details"), entry.get("old_details")) if isinstance(d, dict) and d.get("name_english")), {})
    message_ceb = push_texts.text("undone.message", crop=logged.get("name_cebuano") or name)
    if reason:
        message += f" Reason: {reason}"
        message_ceb += " " + push_texts.text("suggestion.reason", reason=reason)
    for admin_id in users.active_admin_ids():
        notify(admin_id, "admin undone change", "admin_undone_changes", "A crop change was undone", message,
               open_target="/admin/crop-database", source_type="crops", source_id=entry["crop_id"],
               ceb=(push_texts.text("undone.title"), message_ceb))
    return {"undone": log_id, "crop_id": entry["crop_id"]}
