"""User Account Management Subsystem: Admin Account Administration Function (UC14 Master Admin
Dashboard, and UC1 "Admin Signs Up Through an Invite Link"; CLAUDE.md sections 5 and 7).

Invite links (D2 invite_links):
  * A Master Admin makes a link (optionally with the invitee's name, office and position, already
    confirmed through the team's contacts). Unique, single use, expires 7 days after it was made.
    Status: Unused -> Used / Cancelled / Expired. Only Unused links can be cancelled.
  * The link is shared with the phone's Share menu (team decision 9 Dec 2026, docs/changes-from-labs.md
    C35): "saka://invite/<code>". In Expo Go such links cannot open the app, so the invitee taps
    "I have an admin invite" on the Log In screen and pastes the link (or only the code).
  * Invalid, used or cancelled -> "This invite link is invalid, expired, or already used."
    Expired -> wf_21 ("This invite link has expired", with the sent and expiry dates).

Admin sign-up (public, through a link):
  * Fields: first/last name, affiliation (Government Personnel / Non-Government Representative /
    Other with text), office or organization, position, PRC number (optional), mobile number,
    location (C35: admins use farmer features, which need one), Push and SMS alert choices,
    responsibility checkbox. Then a code is texted, as for farmers.
  * An existing farmer number can be upgraded (upgraded_from_farmer = true). A Declined or
    Deactivated admin may be invited again. An Active or Pending admin, or a Master Admin, cannot.
  * Nothing changes role until the code is right (verify-otp calls finish_invited_sign_up): leaving
    before that keeps the link Unused and a farmer stays a farmer. Then: admin_status 'Pending', link
    'Used', every Master Admin is notified.

Master Admin (all actions recorded: verified_by, deactivated_by, created_by, cancelled_by):
  * Verify -> Active + notification. Decline -> Declined + notification; keeps only farmer features.
  * Deactivate (optional reason) -> Deactivated + notification; access to the admin features stops at
    once (every request checks admin_status) and the app shows the farmer screens; past changes stay
    in the change log.
"""

import secrets
from datetime import datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from access import MASTER_ADMIN, CurrentUser, require
from business.notifications import notify
from data import invite_links, locations, notification_settings, sms_subscriptions, users
from services import clock, otp, push_texts, sms, sms_texts

router = APIRouter(prefix="/master-admin", tags=["UC14 Master Admin Dashboard"])
invite_router = APIRouter(prefix="/auth/invite", tags=["UC1 Admin sign-up"])

LINK_DAYS = 7
LINK_PREFIX = "saka://invite/"
INVALID_LINK = "This invite link is invalid, expired, or already used."
AFFILIATIONS = ("Government Personnel", "Non-Government Representative", "Other")
ADMIN_ALERT_SETTINGS = ("admin_crop_changes", "admin_undone_changes", "admin_new_suggestions")
DASHBOARD = "/master-admin/admin-control"


def fail(code: str, status: int, message: str, **extra) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message, **extra})


# ---------------------------------------------------------------------------
# Rules (no database, easy to test)
# ---------------------------------------------------------------------------

def link_status(link: dict, now: datetime) -> str:
    """The link's real status: an Unused link past its expiry date is Expired."""
    if link["status"] == "Unused" and datetime.fromisoformat(link["expires_at"]) <= now:
        return "Expired"
    return link["status"]


def code_from(text: str) -> str:
    """The invitee may paste the whole link ("saka://invite/abc", even inside a message) or the code."""
    text = text.strip()
    if "invite/" in text:
        text = text.split("invite/", 1)[1]
    return text.split()[0].strip(" /.,") if text.split() else ""


def link_view(link: dict, now: datetime) -> dict:
    status = link_status(link, now)
    expires = datetime.fromisoformat(link["expires_at"])
    return {
        "invite_id": link["invite_id"],
        "link": LINK_PREFIX + link["link_code"],
        "link_code": link["link_code"],
        "invitee_name": link.get("invitee_name"),
        "invitee_office": link.get("invitee_office"),
        "invitee_position": link.get("invitee_position"),
        "created_at": link["created_at"],
        "expires_at": link["expires_at"],
        "days_left": max(0, (expires - now).days + (1 if (expires - now).seconds else 0)) if status == "Unused" else 0,
        "status": status,
    }


def full_name(user: dict) -> str:
    return " ".join(part for part in (user.get("first_name"), user.get("last_name")) if part) or "An admin"


# ---------------------------------------------------------------------------
# Invite links (Master Admin)
# ---------------------------------------------------------------------------

def checked_link(invite_id: int) -> dict:
    link = invite_links.get(invite_id)
    if link is None:
        raise fail("invite_not_found", 404, "This invite link was not found.")
    return link


def expire_if_due(link: dict, now: datetime) -> dict:
    """Save "Expired" the first time an expired Unused link is seen."""
    if link["status"] == "Unused" and link_status(link, now) == "Expired":
        invite_links.update(link["invite_id"], {"status": "Expired"})
        link = {**link, "status": "Expired"}
    return link


class InviteRequest(BaseModel):
    invitee_name: str | None = None
    invitee_office: str | None = None
    invitee_position: str | None = None


@router.post("/invites")
def send_invite_link(body: InviteRequest, master: CurrentUser = Depends(require(MASTER_ADMIN))):
    """generateInviteLink(): a new single-use link, valid for 7 days."""
    now = clock.now()

    def text(value: str | None) -> str | None:
        return (value or "").strip() or None

    link = invite_links.add(
        {
            "link_code": secrets.token_urlsafe(12),
            "invitee_name": text(body.invitee_name),
            "invitee_office": text(body.invitee_office),
            "invitee_position": text(body.invitee_position),
            "created_by": master.user_id,
            "created_at": now.isoformat(),
            "expires_at": (now + timedelta(days=LINK_DAYS)).isoformat(),
            "status": "Unused",
        }
    )
    return link_view(link, now)


@router.get("/invites")
def list_invite_links(master: CurrentUser = Depends(require(MASTER_ADMIN))):
    now = clock.now()
    return [link_view(expire_if_due(link, now), now) for link in invite_links.newest()]


@router.post("/invites/{invite_id}/cancel")
def cancel_invite_link(invite_id: int, master: CurrentUser = Depends(require(MASTER_ADMIN))):
    """Only an Unused link can be cancelled."""
    now = clock.now()
    link = expire_if_due(checked_link(invite_id), now)
    if link["status"] != "Unused":
        raise fail("invite_not_unused", 409, f"This invite link is {link['status'].lower()}, so it cannot be cancelled.",
                   link_status=link["status"])
    invite_links.update(invite_id, {"status": "Cancelled", "cancelled_by": master.user_id})
    return link_view({**link, "status": "Cancelled"}, now)


# ---------------------------------------------------------------------------
# Admin accounts (Master Admin)
# ---------------------------------------------------------------------------

def admin_view(row: dict) -> dict:
    return {
        "user_id": row["user_id"],
        "name": full_name(row),
        "affiliation": row.get("affiliation"),
        "office_or_organization": row.get("office_or_organization"),
        "position": row.get("position"),
        "prc_number": row.get("prc_number"),
        "phone_number": sms.mask(row["phone_number"]),  # partly hidden, like the Test SMS list
        "admin_status": row.get("admin_status"),
        "created_at": row.get("created_at"),
        "upgraded_from_farmer": bool(row.get("upgraded_from_farmer")),
        "deactivation_reason": row.get("deactivation_reason"),
    }


@router.get("/admins")
def list_admins(master: CurrentUser = Depends(require(MASTER_ADMIN))):
    """Every admin: Pending first (waiting for verification), then Active, Deactivated, Declined."""
    order = {"Pending": 0, "Active": 1, "Deactivated": 2, "Declined": 3}
    rows = sorted(users.admins(), key=lambda row: order.get(row.get("admin_status"), 4))
    return [admin_view(row) for row in rows]


def checked_admin(user_id: str, allowed_status: str) -> dict:
    row = users.get(user_id)
    if row is None or row["role"] != "admin":
        raise fail("admin_not_found", 404, "This admin account was not found.")
    if row.get("admin_status") != allowed_status:
        raise fail("wrong_admin_status", 409, f"This admin account is {row.get('admin_status')}.",
                   admin_status=row.get("admin_status"))
    return row


@router.post("/admins/{user_id}/verify")
def verify_admin(user_id: str, master: CurrentUser = Depends(require(MASTER_ADMIN))):
    row = checked_admin(user_id, "Pending")
    # tour_seen false: the admin Quick Tour starts at the first log in after approval (UC15).
    users.update(user_id, {"admin_status": "Active", "verified_by": master.user_id, "tour_seen": False})
    notify(user_id, "admin account", None, "Admin account verified",
           "Your SAKA admin account was verified. You can now manage crops.", open_target="/admin/crop-database",
           ceb=push_texts.pair("adminVerified"))
    return admin_view({**row, "admin_status": "Active"})


@router.post("/admins/{user_id}/decline")
def decline_admin(user_id: str, master: CurrentUser = Depends(require(MASTER_ADMIN))):
    row = checked_admin(user_id, "Pending")
    users.update(user_id, {"admin_status": "Declined", "verified_by": master.user_id})
    notify(user_id, "admin account", None, "Admin request declined",
           "Your SAKA admin request was declined. You can still use SAKA as a farmer.", open_target="/farmer/home",
           ceb=push_texts.pair("adminDeclined"))
    return admin_view({**row, "admin_status": "Declined"})


class DeactivateRequest(BaseModel):
    reason: str | None = None


@router.post("/admins/{user_id}/deactivate")
def deactivate_admin(user_id: str, body: DeactivateRequest, master: CurrentUser = Depends(require(MASTER_ADMIN))):
    row = checked_admin(user_id, "Active")
    reason = (body.reason or "").strip() or None
    users.update(user_id, {"admin_status": "Deactivated", "deactivated_by": master.user_id, "deactivation_reason": reason})
    message = "Your SAKA admin access was removed. You can still use SAKA as a farmer."
    title_ceb, message_ceb = push_texts.pair("adminRemoved")
    if reason:
        message += f" Reason: {reason}"
        message_ceb += " " + push_texts.text("suggestion.reason", reason=reason)
    notify(user_id, "admin account", None, "Admin access removed", message, open_target="/farmer/home",
           ceb=(title_ceb, message_ceb))
    return admin_view({**row, "admin_status": "Deactivated", "deactivation_reason": reason})


# ---------------------------------------------------------------------------
# Admin sign-up through an invite link (public)
# ---------------------------------------------------------------------------

def usable_link(raw: str) -> dict:
    """The link if it can still be used; otherwise the matching error (wf_21 for an expired one)."""
    now = clock.now()
    link = invite_links.find_by_code(code_from(raw)) if code_from(raw) else None
    if link is None:
        raise fail("invite_invalid", 404, INVALID_LINK)
    link = expire_if_due(link, now)
    if link["status"] == "Expired":
        raise fail("invite_expired", 410, "This invite link has expired.",
                   created_at=link["created_at"], expires_at=link["expires_at"])
    if link["status"] != "Unused":
        raise fail("invite_invalid", 409, INVALID_LINK)
    return link


@invite_router.get("/{code}")
def open_invite_link(code: str):
    """The invitee opens (pastes) the link: show "You're invited as an admin" (wf_20) or why not."""
    link = usable_link(code)
    return {key: value for key, value in link_view(link, clock.now()).items() if key not in ("invite_id",)}


class AdminSignUpRequest(BaseModel):
    link: str
    first_name: str = ""
    last_name: str = ""
    affiliation: str = ""
    affiliation_other: str | None = None
    office_or_organization: str = ""
    position: str = ""
    prc_number: str | None = None
    phone_number: str = ""
    psgc_code: str = ""
    push_alerts: bool = True
    sms_alerts: bool = False
    responsibility_accepted: bool = False
    language: Literal["English", "Cebu-Bisaya"] = "English"


def sign_up_problems(body: AdminSignUpRequest) -> dict[str, str]:
    """{field: "required" | "invalid"} for every missing or wrong field."""
    found = {}
    for field in ("first_name", "last_name", "office_or_organization", "position"):
        if not getattr(body, field).strip():
            found[field] = "required"
    if not body.affiliation:
        found["affiliation"] = "required"
    elif body.affiliation not in AFFILIATIONS:
        found["affiliation"] = "invalid"
    elif body.affiliation == "Other" and not (body.affiliation_other or "").strip():
        found["affiliation_other"] = "required"
    if otp.normalize_phone(body.phone_number) is None:
        found["phone_number"] = "invalid"
    if not body.psgc_code or not locations.exists(body.psgc_code):
        found["psgc_code"] = "required"
    if not body.responsibility_accepted:
        found["responsibility_accepted"] = "required"
    return found


@invite_router.post("/sign-up")
def admin_sign_up(body: AdminSignUpRequest):
    """signUpAsAdmin(): check the link and the details, keep them, and text a code to the number."""
    link = usable_link(body.link)
    found = sign_up_problems(body)
    if found:
        raise fail("invalid_details", 400, "Please check the highlighted details.", fields=found)
    phone = otp.normalize_phone(body.phone_number)

    user = users.find_by_phone(phone)
    verified = bool(user) and otp.is_phone_verified(user["user_id"])
    if user and verified:
        if user["role"] == "master_admin" or (user["role"] == "admin" and user.get("admin_status") in ("Pending", "Active")):
            raise fail("already_admin", 409, "This number already has an admin account.")
    if user:
        locked_until = otp.parse_time(user.get("locked_until"))
        if otp.is_locked(locked_until, otp.now()):
            raise fail("locked", 423, "Too many wrong tries", locked_until=locked_until.isoformat())
        user_id = user["user_id"]
    else:
        user_id = otp.ensure_auth_user(phone)
        users.create_invited(user_id, phone, body.psgc_code, body.language)

    affiliation = body.affiliation_other.strip() if body.affiliation == "Other" else body.affiliation
    users.update(
        user_id,
        {
            "first_name": body.first_name.strip(),
            "last_name": body.last_name.strip(),
            "affiliation": affiliation,
            "office_or_organization": body.office_or_organization.strip(),
            "position": body.position.strip(),
            "prc_number": (body.prc_number or "").strip() or None,
            "psgc_code": body.psgc_code,
            "invite_id": link["invite_id"],
            "responsibility_accepted": True,
            # a farmer who already had a verified account is upgraded (only applied after the code)
            "upgraded_from_farmer": bool(verified and user and user["role"] == "farmer"),
        },
    )
    notification_settings.create_defaults(user_id)
    notification_settings.save(user_id, dict.fromkeys(ADMIN_ALERT_SETTINGS, body.push_alerts))
    if body.sms_alerts and not (sms_subscriptions.latest_for_user(user_id) or {}).get("is_active"):
        sms_subscriptions.replace_pending(user_id, phone, language=sms_texts.language_code(body.language), psgc_code=body.psgc_code)

    try:
        otp.send_code(phone)
    except otp.OtpError as error:
        raise fail(error.code, error.status, error.message)
    # purpose for "Resend code": an already verified number resends like a log in
    return {"sent_to": phone, "resend_wait_seconds": otp.RESEND_WAIT_SECONDS, "resend_purpose": "login" if verified else "signup"}


def finish_invited_sign_up(user: dict) -> bool:
    """Called after a right code. If the user came through an invite link that is still Unused, the
    account becomes a Pending admin, the link Used, and every Master Admin is told. Returns True then."""
    invite_id = user.get("invite_id")
    if not invite_id or (user["role"] == "admin" and user.get("admin_status") in ("Pending", "Active")):
        return False
    link = invite_links.get(invite_id)
    if link is None or link_status(link, clock.now()) != "Unused":
        return False
    users.update(user["user_id"], {"role": "admin", "admin_status": "Pending"})
    invite_links.update(invite_id, {"status": "Used"})
    name = full_name(user)
    office = user.get("office_or_organization") or ""
    for master_id in users.master_admin_ids():
        notify(master_id, "admin signed up", None, "New admin waiting for verification",
               f"{name} ({office}) signed up as an admin and is waiting for verification.",
               open_target=DASHBOARD, source_type="users")
    return True
