"""Season Check Service (UC17): season periods from the usual season months."""

from datetime import date

from services import season_check as sc

CEBU = [
    {"province": "Cebu", "season_type": "rainy", "start_month": 6, "end_month": 11},
    {"province": "Cebu", "season_type": "dry", "start_month": 12, "end_month": 5},
    {"province": "Cebu", "season_type": "cool", "start_month": 12, "end_month": 2},
]


def test_rainy_season_is_june_1_to_november_30():
    assert sc.period(2026, 6, 11) == (date(2026, 6, 1), date(2026, 11, 30))


def test_dry_season_wraps_into_the_next_year():
    assert sc.period(2026, 12, 5) == (date(2026, 12, 1), date(2027, 5, 31))
    assert sc.period(2027, 12, 2) == (date(2027, 12, 1), date(2028, 2, 29))  # 2028 is a leap year


def test_last_this_and_next_year_are_made_once():
    new = sc.missing_periods(CEBU, {}, date(2026, 12, 6))
    assert len(new) == 9
    assert {p["start_date"] for p in new if p["season_type"] == "rainy"} == {"2025-06-01", "2026-06-01", "2027-06-01"}
    saved = {"Cebu": {(p["season_type"], p["start_date"]) for p in new}}
    assert sc.missing_periods(CEBU, saved, date(2026, 12, 6)) == []
