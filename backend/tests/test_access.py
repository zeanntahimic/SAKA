"""Tests for Role and Access Control (no internet or database needed)."""

import pytest
from fastapi import HTTPException

from access import ADMIN, FARMER, MASTER_ADMIN, CurrentUser, check_access


def make_user(role, admin_status=None):
    return CurrentUser(user_id="u1", role=role, admin_status=admin_status, psgc_code=None, language="English")


def test_farmer_can_use_farmer_features():
    check_access(make_user("farmer"), (FARMER,))


def test_farmer_cannot_open_crop_management():
    with pytest.raises(HTTPException) as error:
        check_access(make_user("farmer"), (ADMIN,))
    assert error.value.status_code == 403


def test_active_admin_gets_admin_and_farmer_features():
    admin = make_user("admin", "Active")
    check_access(admin, (ADMIN,))
    check_access(admin, (FARMER,))


@pytest.mark.parametrize("status", ["Pending", "Declined", "Deactivated"])
def test_admin_who_is_not_active_cannot_open_admin_dashboard(status):
    with pytest.raises(HTTPException):
        check_access(make_user("admin", status), (ADMIN,))


def test_master_admin_has_master_features_only():
    master = make_user("master_admin")
    check_access(master, (MASTER_ADMIN,))
    with pytest.raises(HTTPException):
        check_access(master, (FARMER,))
