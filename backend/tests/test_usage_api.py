"""Usage recording (UC16 rules, used by UC2): anonymous, search text only for no-result searches."""

from fastapi.testclient import TestClient

import main
from business import usage
from data import usage_events

client = TestClient(main.app)


def capture(monkeypatch):
    saved = []
    monkeypatch.setattr(usage_events, "add", lambda **event: saved.append(event))
    return saved


def test_guest_crop_view_is_recorded_without_location(monkeypatch):
    saved = capture(monkeypatch)
    response = client.post("/usage/events", json={"event_type": "crop view", "crop_id": 3, "search_text": "x"})
    assert response.status_code == 204
    assert saved == [{"event_type": "crop view", "crop_id": 3, "psgc_code": None, "search_text": None}]


def test_no_result_search_keeps_cleaned_text(monkeypatch):
    saved = capture(monkeypatch)
    client.post("/usage/events", json={"event_type": "search no results", "search_text": "  Kamoteng KAHOY "})
    assert saved == [
        {"event_type": "search no results", "crop_id": None, "psgc_code": None, "search_text": "kamoteng kahoy"}
    ]


def test_empty_search_or_missing_crop_is_not_saved(monkeypatch):
    saved = capture(monkeypatch)
    client.post("/usage/events", json={"event_type": "search no results", "search_text": "   "})
    client.post("/usage/events", json={"event_type": "crop view"})
    assert saved == []


def test_unknown_event_type_is_refused(monkeypatch):
    capture(monkeypatch)
    response = client.post("/usage/events", json={"event_type": "phone number", "search_text": "0917"})
    assert response.status_code == 422


def test_logged_in_user_adds_only_their_city(monkeypatch):
    saved = capture(monkeypatch)
    from access import CurrentUser, optional_current_user

    main.app.dependency_overrides[optional_current_user] = lambda: CurrentUser(
        user_id="u1", role="farmer", admin_status=None, psgc_code="0702211000", language="English"
    )
    try:
        client.post("/usage/events", json={"event_type": "crop view", "crop_id": 1})
    finally:
        main.app.dependency_overrides.clear()
    assert saved[0]["psgc_code"] == "0702211000"
    assert "u1" not in str(saved)


def test_long_search_text_is_cut():
    body = usage.UsageEventRequest(event_type="search no results", search_text="a" * 500)
    assert len(usage.clean_event(body, None)["search_text"]) == usage.MAX_SEARCH_TEXT


def test_save_is_recorded_like_a_crop_view(monkeypatch):
    saved = capture(monkeypatch)
    client.post("/usage/events", json={"event_type": "save", "crop_id": 4, "search_text": "secret"})
    client.post("/usage/events", json={"event_type": "save"})
    assert saved == [{"event_type": "save", "crop_id": 4, "psgc_code": None, "search_text": None}]
