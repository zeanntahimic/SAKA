"""UC16 Crop Usage Statistics: periods, totals, the "fewer than 5" rule, access, CSV."""

from datetime import date

from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from business import statistics
from data import crops, locations, sms_subscriptions, usage_events, usage_statistics, users

client = TestClient(main.app)
TALISAY = "0702250000"
DANAO = "0702217000"


def event(event_type, crop_id=None, place=TALISAY, day="2026-12-07", text=None):
    return {"event_type": event_type, "crop_id": crop_id, "psgc_code": place, "event_date": day, "search_text": text}


# --- rules ---------------------------------------------------------------

def test_period_starts():
    tuesday = date(2026, 12, 8)
    assert statistics.period_start("this week", tuesday) == date(2026, 12, 7)  # Monday
    assert statistics.period_start("this month", tuesday) == date(2026, 12, 1)
    assert statistics.period_start("this year", tuesday) == date(2026, 1, 1)
    assert statistics.period_start("all time", tuesday) is None


def test_counts_below_5_are_hidden():
    assert statistics.shown(0) == 0
    assert [statistics.shown(n) for n in (1, 2, 3, 4)] == ["fewer than 5"] * 4
    assert statistics.shown(5) == 5
    assert statistics.shown(120) == 120


def test_events_are_totalled_per_crop_and_search():
    events = [event("crop view", 1)] * 6 + [event("add to My Crops", 1)] * 2 + [
        event("weather check", 2),
        event("planting plan", 2),
        event("search no results", text="malunggay"),
        event("search no results", text="malunggay"),
        event("crop view", None),  # crop was deleted: counted in the total only
    ]
    counted = statistics.total_events(events)
    assert counted["summary"]["views"] == 7
    assert counted["summary"]["my_crops"] == 2
    assert counted["crop_totals"]["1"]["views"] == 6
    assert counted["crop_totals"]["2"]["plans"] == 1
    assert counted["no_result_searches"] == {"malunggay": 2}


def test_in_period_filters_date_and_place():
    events = [event("crop view", 1, TALISAY, "2026-11-30"), event("crop view", 1, TALISAY, "2026-12-07"),
              event("crop view", 1, DANAO, "2026-12-08"), event("crop view", 1, None, "2026-12-08")]
    assert len(statistics.in_period(events, date(2026, 12, 7), None)) == 3  # guests count for all of Cebu
    assert len(statistics.in_period(events, date(2026, 12, 7), TALISAY)) == 1
    assert len(statistics.in_period(events, None, TALISAY)) == 2


def test_display_hides_small_counts_and_sorts():
    events = [event("crop view", 1)] * 8 + [event("add to My Crops", 1)] * 6 + [event("add to My Crops", 2)] * 3 + [
        event("search no results", text="kadyos")
    ] * 7 + [event("search no results", text="sayote")]
    row = statistics.totals_row(events, {TALISAY: 12, DANAO: 2}, {TALISAY: 3}, None)
    shown = statistics.for_display(
        row,
        {1: {"name_english": "Pechay", "name_cebuano": "Petsay"}, 2: {"name_english": "Corn", "name_cebuano": "Mais"}},
        {TALISAY: "Talisay City", DANAO: "Danao City"},
    )
    assert shown["has_data"] is True
    assert [(c["name_english"], c["count"]) for c in shown["most_planted"]] == [("Pechay", 6), ("Corn", "fewer than 5")]
    assert shown["not_found"] == [{"search_text": "kadyos", "count": 7}, {"search_text": "sayote", "count": "fewer than 5"}]
    danao = next(p for p in shown["locations"] if p["psgc_code"] == DANAO)
    assert danao["farmers"] == "fewer than 5" and danao["sms_subscribers"] == 0
    talisay = next(p for p in shown["locations"] if p["psgc_code"] == TALISAY)
    assert talisay["farmers"] == 12 and talisay["sms_subscribers"] == "fewer than 5"


def test_one_place_keeps_only_its_own_user_counts():
    row = statistics.totals_row([], {TALISAY: 12, DANAO: 9}, {TALISAY: 6}, DANAO)
    assert row["farmers_per_location"] == {DANAO: 9}
    assert row["subscribers_per_location"] == {DANAO: 0}


def test_no_events_says_no_data():
    shown = statistics.for_display(statistics.totals_row([], {}, {}, None), {}, {})
    assert shown["has_data"] is False
    assert shown["message"] == "No data for this period yet."


def test_no_personal_details_in_saved_totals():
    row = statistics.totals_row([event("crop view", 1)], {TALISAY: 5}, {}, None)
    text = str(row)
    assert "phone" not in text and "user_id" not in text


# --- daily run and routes -------------------------------------------------

def fake_database(monkeypatch, events):
    saved = {}
    monkeypatch.setattr(usage_events, "since", lambda start: [e for e in events if start is None or e["event_date"] >= start.isoformat()])
    monkeypatch.setattr(users, "count_by_location", lambda: {TALISAY: 7})
    monkeypatch.setattr(sms_subscriptions, "active_count_by_location", lambda: {TALISAY: 2})
    monkeypatch.setattr(locations, "all_locations", lambda: [
        {"psgc_code": TALISAY, "province": "Cebu", "city_municipality": "Talisay City"},
        {"psgc_code": DANAO, "province": "Cebu", "city_municipality": "Danao City"},
    ])
    monkeypatch.setattr(locations, "exists", lambda code: code in (TALISAY, DANAO))
    monkeypatch.setattr(crops, "names", lambda: [{"crop_id": 1, "name_english": "Pechay", "name_cebuano": "Petsay"}])
    monkeypatch.setattr(usage_statistics, "get", lambda period, place: saved.get((period, place)))
    monkeypatch.setattr(usage_statistics, "replace",
                        lambda period, place, row: saved.__setitem__((period, place), {**row, "period": period, "location_filter": place}))
    return saved


def test_daily_run_saves_every_period_and_place(monkeypatch):
    saved = fake_database(monkeypatch, [event("crop view", 1, day="2026-12-08"), event("crop view", 1, day="2026-06-01")])
    assert statistics.update_daily_totals(date(2026, 12, 8)) == 4 * 3  # 4 periods x (all of Cebu + 2 places)
    assert saved[("this week", None)]["crop_totals"]["summary"]["views"] == 1
    assert saved[("this year", None)]["crop_totals"]["summary"]["views"] == 2
    assert saved[("all time", DANAO)]["crop_totals"]["summary"]["views"] == 0


def as_user(role, admin_status=None):
    main.app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id="u1", role=role, admin_status=admin_status, psgc_code=TALISAY, language="English"
    )


def test_only_active_admins_and_master_admin_can_open(monkeypatch):
    fake_database(monkeypatch, [event("crop view", 1)] * 5)
    try:
        for role, status, expected in (("farmer", None, 403), ("admin", "Pending", 403), ("admin", "Active", 200),
                                       ("master_admin", None, 200)):
            as_user(role, status)
            assert client.get("/statistics?period=all").status_code == expected, role
    finally:
        main.app.dependency_overrides.clear()


def test_statistics_route_and_csv(monkeypatch):
    fake_database(monkeypatch, [event("crop view", 1)] * 6 + [event("search no results", text="gabi")])
    as_user("admin", "Active")
    try:
        body = client.get(f"/statistics?period=all&psgc_code={TALISAY}").json()
        assert body["summary"]["views"] == 6
        assert body["crops"][0]["name_english"] == "Pechay"
        assert body["not_found"] == [{"search_text": "gabi", "count": "fewer than 5"}]
        assert len(body["places"]) == 2

        report = client.get(f"/statistics/report.csv?period=all&psgc_code={TALISAY}")
        assert report.status_code == 200
        assert report.headers["content-type"].startswith("text/csv")
        assert "Talisay City" in report.text and "fewer than 5" in report.text and "Pechay" in report.text

        assert client.get("/statistics?period=all&psgc_code=999").status_code == 404
    finally:
        main.app.dependency_overrides.clear()
