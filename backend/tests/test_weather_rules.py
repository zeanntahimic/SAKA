"""Weather Rule Engine (UC9): levels, the planting check, the harvest check and storm advice."""

from datetime import date

from services import weather_rules as rules
from services.weather_rules import Thresholds

LIMITS = Thresholds(storm_wind=62, storm_rain=15, storm_rain_hours=2, caution_wind=39, caution_rain=7.5, caution_rain_hours=2)
PECHAY = {"ideal_temp_min": 18, "ideal_temp_max": 22, "max_rainfall": 30}
HOURS = 7 * 24


def calm(hours=HOURS, wind=10.0, rain=0.0, temp=20.0):
    return [wind] * hours, [rain] * hours, [temp] * hours


# --- weather level ------------------------------------------------------------------


def test_calm_weather_is_clear():
    wind, rain, _ = calm()
    assert rules.weather_level(wind, rain, LIMITS) == rules.CLEAR


def test_wind_of_62_is_a_storm_and_39_is_caution():
    wind, rain, _ = calm()
    wind[30] = 62
    assert rules.weather_level(wind, rain, LIMITS) == rules.STORM
    wind[30] = 61.9
    assert rules.weather_level(wind, rain, LIMITS) == rules.CAUTION
    wind[30] = 38.9
    assert rules.weather_level(wind, rain, LIMITS) == rules.CLEAR


def test_heavy_rain_must_last_two_hours_in_a_row():
    wind, rain, _ = calm()
    rain[10] = 20
    rain[12] = 20  # two heavy hours, but not in a row
    assert rules.weather_level(wind, rain, LIMITS) == rules.CLEAR
    rain[11] = 15  # now hours 10-12 are all >= 15
    assert rules.weather_level(wind, rain, LIMITS) == rules.STORM


def test_one_hour_of_rain_is_not_caution():
    wind, rain, _ = calm()
    rain[10] = 20
    assert rules.weather_level(wind, rain, LIMITS) == rules.CLEAR


def test_rain_of_7_5_for_two_hours_is_caution():
    wind, rain, _ = calm()
    rain[5] = rain[6] = 7.5
    assert rules.weather_level(wind, rain, LIMITS) == rules.CAUTION


def test_first_storm_hour_is_found():
    wind, rain, _ = calm()
    rain[40] = rain[41] = 16
    wind[50] = 70
    assert rules.first_storm_hour(wind, rain, LIMITS) == 40


# --- planting check (team rule "strict") ----------------------------------------------


def test_clear_and_every_day_ideal_is_recommended():
    check = rules.check_planting(PECHAY, *calm(), LIMITS)
    assert check["result"] == rules.RECOMMENDED
    assert check["days"] == 7 and check["days_not_ideal"] == 0


def test_one_day_too_hot_is_moderately_recommended():
    wind, rain, temp = calm()
    for hour in range(24, 48):
        temp[hour] = 30
    check = rules.check_planting(PECHAY, wind, rain, temp, LIMITS)
    assert check["result"] == rules.MODERATELY_RECOMMENDED
    assert check["days_not_ideal"] == 1


def test_one_day_too_much_rain_is_moderately_recommended():
    wind, rain, temp = calm()
    for hour in range(0, 6):
        rain[hour] = 6  # 36 mm that day, max is 30 mm per day, but never 7.5 mm in an hour
    check = rules.check_planting(PECHAY, wind, rain, temp, LIMITS)
    assert check["level"] == rules.CLEAR
    assert check["result"] == rules.MODERATELY_RECOMMENDED


def test_caution_with_ideal_days_is_moderately_recommended():
    wind, rain, temp = calm()
    wind[100] = 45
    assert rules.check_planting(PECHAY, wind, rain, temp, LIMITS)["result"] == rules.MODERATELY_RECOMMENDED


def test_storm_is_not_recommended_even_on_ideal_days():
    wind, rain, temp = calm()
    wind[100] = 80
    assert rules.check_planting(PECHAY, wind, rain, temp, LIMITS)["result"] == rules.NOT_RECOMMENDED


def test_summary_numbers_for_the_screen():
    wind, rain, temp = calm()
    temp[3], temp[4] = 17.6, 21.6
    rain[7] = 4.4
    check = rules.check_planting(PECHAY, wind, rain, temp, LIMITS)
    assert (check["temp_min"], check["temp_max"], check["rain_total"]) == (18, 22, 4)


def test_crop_without_ideal_values_cannot_be_checked():
    assert rules.has_ideal_weather_values(PECHAY)
    assert not rules.has_ideal_weather_values({**PECHAY, "max_rainfall": None})
    assert not rules.has_ideal_weather_values({**PECHAY, "ideal_temp_min": None})


# --- harvest check --------------------------------------------------------------------

HARVEST, EARLY = date(2026, 12, 10), date(2026, 12, 4)


def test_harvest_date_arrived_is_recommended():
    assert rules.check_harvest(date(2026, 12, 10), HARVEST, EARLY, storm_forecast=False) == rules.RECOMMENDED
    assert rules.check_harvest(date(2026, 12, 15), HARVEST, EARLY, storm_forecast=True) == rules.RECOMMENDED


def test_early_window_with_storm_is_moderately_recommended():
    assert rules.check_harvest(date(2026, 12, 4), HARVEST, EARLY, storm_forecast=True) == rules.MODERATELY_RECOMMENDED


def test_early_window_without_storm_or_too_early_is_not_yet():
    assert rules.check_harvest(date(2026, 12, 5), HARVEST, EARLY, storm_forecast=False) == rules.NOT_RECOMMENDED_YET
    assert rules.check_harvest(date(2026, 12, 3), HARVEST, EARLY, storm_forecast=True) == rules.NOT_RECOMMENDED_YET


def test_storm_advice_from_85_percent():
    assert rules.crop_advice(0.85, 0.15) == rules.HARVEST_EARLY
    assert rules.crop_advice(0.84, 0.15) == rules.PROTECT_CROP


# --- all-clear (UC12) ---------------------------------------------------------------


def test_all_clear_only_when_every_hour_is_below_39_kmh_and_7_5_mm():
    wind, rain, _ = calm(hours=72)
    assert rules.is_all_clear(wind, rain, 39, 7.5)
    wind[5] = 39
    assert not rules.is_all_clear(wind, rain, 39, 7.5)
    wind[5] = 38.9
    rain[40] = 7.5  # one hour is enough to keep the storm alert
    assert not rules.is_all_clear(wind, rain, 39, 7.5)


def test_no_forecast_hours_is_never_all_clear():
    assert not rules.is_all_clear([], [], 39, 7.5)
