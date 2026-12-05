"""Role and Access Control (top of the Business Layer, Lab 11 / CLAUDE.md section 4).

Every backend route that needs an account uses require(...) so the role is checked in one place.
Routes that guests may use simply do not use require(...).

    @router.get("/my-crops")
    def view_my_crops(user: CurrentUser = Depends(require(FARMER))): ...
"""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request

from data.supabase_client import get_client

# The features each role can reach. An Active admin also gets all farmer features.
FARMER = "farmer"
ADMIN = "admin"
MASTER_ADMIN = "master_admin"


@dataclass
class CurrentUser:
    user_id: str
    role: str                 # value of users.role: 'farmer', 'admin' or 'master_admin'
    admin_status: str | None  # 'Pending', 'Active', 'Declined', 'Deactivated' (admins only)
    psgc_code: str | None
    language: str

    def feature_roles(self) -> set[str]:
        """Which feature groups this user may open."""
        if self.role == MASTER_ADMIN:
            return {MASTER_ADMIN}
        if self.role == ADMIN and self.admin_status == "Active":
            return {ADMIN, FARMER}
        # Farmers, and admins who are not Active, only get farmer features.
        # TODO(team): confirm what a *Pending* admin who never had a farmer account may use.
        return {FARMER}


def check_access(user: CurrentUser, allowed: tuple[str, ...]) -> None:
    """Stop the request (403) if none of the user's feature roles is allowed."""
    if not user.feature_roles() & set(allowed):
        raise HTTPException(status_code=403, detail="You do not have access to this feature.")


def get_current_user(request: Request) -> CurrentUser:
    """Find who is calling, from the Supabase login token the app sends
    ("Authorization: Bearer <token>"), then load their SAKA account row."""
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Please log in to use this feature.")
    token = header.removeprefix("Bearer ")

    client = get_client()
    try:
        auth_user = client.auth.get_user(token).user
    except Exception:
        auth_user = None
    if auth_user is None:
        raise HTTPException(status_code=401, detail="Your session has ended. Please log in again.")

    rows = (
        client.table("users")
        .select("user_id, role, admin_status, psgc_code, language")
        .eq("user_id", auth_user.id)
        .limit(1)
        .execute()
        .data
    )
    if not rows:
        raise HTTPException(status_code=403, detail="This number has no account. Please sign up.")
    return CurrentUser(**rows[0])


def optional_current_user(request: Request) -> CurrentUser | None:
    """For routes guests may use too: the logged-in user, or None for a guest."""
    if not request.headers.get("Authorization", "").startswith("Bearer "):
        return None
    try:
        return get_current_user(request)
    except HTTPException:
        return None  # an old or broken login token: treat the caller as a guest


def require(*allowed: str):
    """Use as Depends(require(FARMER)) or Depends(require(ADMIN, MASTER_ADMIN))."""

    def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        check_access(user, allowed)
        return user

    return dependency
