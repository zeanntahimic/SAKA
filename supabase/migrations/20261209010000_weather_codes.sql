-- Weather descriptions on the Home screen ("Partly cloudy", "Rain", "Thunderstorm"), 9 Dec 2026.
-- Open-Meteo's hourly weather_code (WMO code) is saved next to wind, rain and temperature, so the app
-- can show words and pictures like the old Figma draft (docs/changes-from-labs.md C37).
-- Not in the Lab 12 ERD: one new list on D12 weather_forecasts. Older rows keep an empty list.
-- Run this once in the Supabase SQL Editor.

alter table weather_forecasts
  add column if not exists hourly_weather_code smallint[] not null default '{}';
