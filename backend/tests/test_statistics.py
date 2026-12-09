"""UC16 Crop Usage Statistics: periods, totals, "fewer than 5", access, crop details, PDF/CSV reports."""

from datetime import date

from fastapi.testclient import TestClient

import main
from access import CurrentUser, get_current_user
from business import statistics
from data import crops, locations, my_crops, saved_crops, sms_subscriptions, usage_events, usage_statistics, users

client = TestClient(main.app)
TALISAY = "0702250000"
DANAO = "0702217000"
NAMES = {1: {"name_english": "Pechay", "name_cebuano": "Petsay"}, 2: {"name_english": "Corn", "name_cebuano": "Mais"}}
PLACES = {TALISAY: "Talisay City", DANAO: "Danao City"}


def event(event_type, crop_id=None, place=TALISAY, day="2026-12-07", text=None):
    return {"event_type": event_type, "crop_id": crop_id, "psgc_code": place, "event_date": day, "search_text": text}


def totals(events, saved=(), planted_now=(), farmers=None, subscribers=None, location=None):
    return statistics.compute_daily_totals(list(events), list(saved), list(planted_now), farmers or {}, subscribers or {}, location)


# --- rules ---------------------------------------------------------------

def test_period_starts():
    tuesday = date(2026, 12, 8)
    assert statistics.period_start("this week", tuesday) == date(2026, 12, 7)  # Monday
    assert statistics.period_start("this month", tuesday) == date(2026, 12, 1)
    assert statistics.period_start("this year", tuesday) == date(2026, 1, 1)
    assert statistics.period_start("all time", tuesday) is None


def test_counts_below_5_are_hidden():
    assert statistics.hide_small_count(0) == 0
    assert [statistics.hide_small_count(n) for n in (1, 2, 3, 4)] == ["fewer than 5"] * 4
    assert statistics.hide_small_count(5) == 5


def test_in_period_filters_date_and_place():
    events = [event("crop view", 1, TALISAY, "2026-11-30"), event("crop view", 1, TALISAY, "2026-12-07"),
              event("crop view", 1, DANAO, "2026-12-08"), event("crop view", 1, None, "2026-12-08")]
    assert len(statistics.in_period(events, date(2026, 12, 7), None)) == 3  # guests count for all of Cebu
    assert len(statistics.in_period(events, date(2026, 12, 7), TALISAY)) == 1
    assert len(statistics.in_period(events, None, TALISAY)) == 2


def test_crop_table_has_every_lab_column():
    row = totals(
        [event("crop view", 1)] * 6 + [event("add to My Crops", 1), event("harvested", 1), event("removed", 1),
                                       event("auto-cleared", 1), event("weather check", 1), event("planting plan", 1),
                                       event("crop view", None)],
        saved=[{"crop_id": 1, "psgc_code": TALISAY}] * 7,
        planted_now=[{"crop_id": 1, "psgc_code": TALISAY}, {"crop_id": 2, "psgc_code": DANAO}],
    )
    crop = row["crop_totals"]["crops"]["1"]
    assert crop == {"views": 6, "saved_now": 7, "my_crops_now": 1, "planted": 1, "harvested": 1, "removed": 1,
                    "auto_cleared": 1, "weather_checks": 1, "plans": 1}
    assert row["crop_totals"]["summary"]["views"] == 7  # the deleted crop's view counts in the total
    assert row["crop_totals"]["summary"]["my_crops_now"] == 2


def test_place_filter_keeps_only_that_place():
    row = totals([event("crop view", 1, DANAO)], saved=[{"crop_id": 1, "psgc_code": TALISAY}],
                 farmers={TALISAY: 12, DANAO: 9}, subscribers={TALISAY: 6}, location=DANAO)
    assert row["crop_totals"]["summary"]["saved_now"] == 0
    assert row["farmers_per_location"] == {DANAO: 9}
    assert row["subscribers_per_location"] == {DANAO: 0}


def test_display_lists_and_small_counts():
    events = ([event("crop view", 2)] * 9 + [event("crop view", 1)] * 3 + [event("add to My Crops", 1)] * 6
              + [event("add to My Crops", 2)] * 2 + [event("search no results", text="kadyos")] * 7
              + [event("search no results", text="sayote")])
    shown = statistics.for_display(totals(events, farmers={TALISAY: 12, DANAO: 2}, subscribers={TALISAY: 3}), NAMES, PLACES)
    assert shown["has_data"] is True
    assert [(c["name_english"], c["count"]) for c in shown["most_viewed"]] == [("Corn", 9), ("Pechay", "fewer than 5")]
    assert [(c["name_english"], c["count"]) for c in shown["most_planted"]] == [("Pechay", 6), ("Corn", "fewer than 5")]
    assert shown["not_found"] == [{"search_text": "kadyos", "count": 7}, {"search_text": "sayote", "count": "fewer than 5"}]
    danao = next(p for p in shown["locations"] if p["psgc_code"] == DANAO)
    assert danao["farmers"] == "fewer than 5" and danao["sms_subscribers"] == 0
    pechay = next(c for c in shown["crops"] if c["crop_id"] == 1)
    assert pechay["views"] == "fewer than 5" and pechay["planted"] == 6


def test_no_events_in_period_says_no_data_even_with_crops_planted():
    shown = statistics.for_display(totals([], planted_now=[{"crop_id": 1, "psgc_code": TALISAY}] * 9), NAMES, PLACES)
    assert shown["has_data"] is False
    assert shown["message"] == "No data for this period yet."


def test_no_personal_details_in_saved_totals():
    text = str(totals([event("crop view", 1)], saved=[{"crop_id": 1, "psgc_code": TALISAY}], farmers={TALISAY: 5}))
    assert "phone" not in text and "user_id" not in text


# --- daily run and routes -------------------------------------------------

def fake_database(monkeypatch, events):
    saved = {}
    monkeypatch.setattr(usage_events, "since", lambda start: [e for e in events if start is None or e["event_date"] >= start.isoformat()])
    monkeypatch.setattr(saved_crops, "crop_places", lambda: [{"crop_id": 1, "psgc_code": TALISAY}])
    monkeypatch.setattr(my_crops, "crop_places", lambda: [])
    monkeypatch.setattr(users, "count_by_location", lambda: {TALISAY: 7})
    monkeypatch.setattr(users, "display_name", lambda user_id: "Jose Potracio")
    monkeypatch.setattr(sms_subscriptions, "active_count_by_location", lambda: {TALISAY: 2})
    monkeypatch.setattr(locations, "all_locations", lambda: [
        {"psgc_code": code, "province": "Cebu", "city_municipality": name} for code, name in PLACES.items()])
    monkeypatch.setattr(locations, "exists", lambda code: code in PLACES)
    monkeypatch.setattr(crops, "names", lambda: [{"crop_id": cid, **names} for cid, names in NAMES.items()])
    monkeypatch.setattr(crops, "get", lambda cid: {"crop_id": cid, **NAMES[cid]} if cid in NAMES else None)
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
        user_id="u1", role=role, admin_status=admin_status, psgc_code=TALISAY, language="English")


def test_only_active_admins_and_master_admin_can_open(monkeypatch):
    fake_database(monkeypatch, [event("crop view", 1)] * 5)
    try:
        for role, status, expected in (("farmer", None, 403), ("admin", "Pending", 403), ("admin", "Deactivated", 403),
                                       ("admin", "Active", 200), ("master_admin", None, 200)):
            as_user(role, status)
            assert client.get("/statistics?period=all").status_code == expected, (role, status)
            assert client.post("/statistics/report", json={"file_format": "CSV"}).status_code == expected, (role, status)
    finally:
        main.app.dependency_overrides.clear()


def test_statistics_and_crop_details(monkeypatch):
    fake_database(monkeypatch, [event("crop view", 1)] * 6 + [event("search no results", text="gabi")])
    as_user("admin", "Active")
    try:
        body = client.get(f"/statistics?period=all&psgc_code={TALISAY}").json()
        assert body["summary"]["views"] == 6
        assert body["most_viewed"][0]["name_english"] == "Pechay"
        assert body["not_found"] == [{"search_text": "gabi", "count": "fewer than 5"}]
        assert len(body["places"]) == 2

        detail = client.get("/statistics/crops/1?period=all").json()["crop"]
        assert detail["views"] == 6 and detail["saved_now"] == "fewer than 5"
        assert client.get("/statistics/crops/2?period=all").json()["crop"]["views"] == 0  # no events: zeros
        assert client.get("/statistics/crops/99?period=all").status_code == 404
        assert client.get("/statistics?period=all&psgc_code=999").status_code == 404
    finally:
        main.app.dependency_overrides.clear()


def test_report_links_give_pdf_and_csv_once(monkeypatch):
    fake_database(monkeypatch, [event("crop view", 1)] * 6)
    as_user("master_admin")
    try:
        csv_link = client.post("/statistics/report", json={"period": "all", "file_format": "CSV"}).json()["path"]
        pdf_link = client.post("/statistics/report", json={"period": "all", "psgc_code": TALISAY, "file_format": "PDF"}).json()["path"]
    finally:
        main.app.dependency_overrides.clear()

    csv_file = client.get(csv_link)  # no login header: the phone's browser opens it
    assert csv_file.status_code == 200 and csv_file.headers["content-type"].startswith("text/csv")
    text = csv_file.content.decode("utf-8-sig")
    assert "Pechay" in text and "fewer than 5" in text and "Jose Potracio (Master Admin)" in text and "All of Cebu" in text

    pdf_file = client.get(pdf_link)
    assert pdf_file.status_code == 200 and pdf_file.content.startswith(b"%PDF")

    assert client.get(csv_link).status_code == 404  # one use only
    assert client.get("/statistics/report/made-up").status_code == 404


def test_expired_report_link(monkeypatch):
    fake_database(monkeypatch, [])
    as_user("admin", "Active")
    try:
        link = client.post("/statistics/report", json={"file_format": "PDF"}).json()["path"]
    finally:
        main.app.dependency_overrides.clear()
    monkeypatch.setattr(statistics.time, "time", lambda: 10**12)
    assert client.get(link).status_code == 404


def test_empty_period_report_says_no_data(monkeypatch):
    fake_database(monkeypatch, [])
    content, media_type, _ = statistics.build_report("week", None, "CSV", "Test Admin (Admin)")
    assert "No data for this period yet." in content.decode("utf-8-sig")
    pdf, media_type, name = statistics.build_report("week", None, "PDF", "Test Admin (Admin)")
    assert pdf.startswith(b"%PDF") and name.endswith(".pdf")


def test_page_counts_new_events_without_waiting_for_the_daily_run(monkeypatch):
    """C34: an old saved total (from this morning) is not shown; the page adds up the events again."""
    events = [event("harvested", 1)] * 5
    saved = fake_database(monkeypatch, events)
    saved[("all time", None)] = {"period": "all time", "location_filter": None, "updated_at": "2026-12-08T22:00:00+00:00",
                                 "crop_totals": {"summary": {"harvested": 0}, "crops": {}, "period_events": 0}}
    as_user("admin", "Active")
    try:
        assert client.get("/statistics?period=all").json()["summary"]["harvested"] == 5
        events.append(event("harvested", 1))  # one more harvest a minute later
        assert client.get("/statistics?period=all").json()["summary"]["harvested"] == 6
    finally:
        main.app.dependency_overrides.clear()
