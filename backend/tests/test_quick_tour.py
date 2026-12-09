"""UC15 Quick Tour: the backend only remembers that the account's tour was seen."""

from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from data import users

client = TestClient(main.app)


def as_user(role, status=None):
    main.app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id="u1", role=role, admin_status=status, psgc_code=None, language="English")


def test_farmers_and_admins_mark_their_tour_seen(monkeypatch):
    updates = []
    monkeypatch.setattr(users, "update", lambda user_id, fields: updates.append((user_id, fields)))
    try:
        for role, status in (("farmer", None), ("admin", "Active"), ("admin", "Pending")):
            as_user(role, status)
            assert client.post("/tour/seen").status_code == 204
        assert updates == [("u1", {"tour_seen": True})] * 3
        as_user("master_admin")  # the Master Admin has no tour
        assert client.post("/tour/seen").status_code == 403
    finally:
        main.app.dependency_overrides.clear()
