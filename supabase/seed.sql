-- SAKA seed data
-- Values come from the lab documents or from team decisions (5 Dec 2026).
-- Anything not decided yet is left as a TODO (CLAUDE.md: "do not invent").

-- ---------------------------------------------------------------------------
-- Weather rule engine numbers (names follow the Lab 8 "Weather Rule Engine" class)
--
-- Levels:  Clear   = wind < 39 km/h and rain < 7.5 mm/h
--          Caution = wind >= 39 km/h, or rain >= 7.5 mm/h for 2 hours
--          Storm   = wind >= 62 km/h, or rain >= 15 mm/h for 2 hours
-- These cut-offs follow PAGASA's own: Wind Signal No. 1 is 39–61 km/h and No. 2 starts at
-- 62 km/h; the yellow rainfall warning is 7.5–15 mm in one hour and orange starts at 15 mm.
-- SAKA does not read PAGASA warnings; it only uses the same numbers on Open-Meteo forecasts.
-- ---------------------------------------------------------------------------
insert into public.app_config (key, value, description) values
  ('storm_wind',           62,   'Storm if wind reaches this many km/h in the next 3 days (UC12).'),
  ('storm_rain',           15,   'Storm if rain reaches this many mm per hour ...'),
  ('storm_rain_hours',     2,    '... for this many hours (UC12).'),
  ('caution_wind',         39,   'Caution if wind reaches this many km/h (team decision, PAGASA Signal No. 1).'),
  ('caution_rain',         7.5,  'Caution if rain reaches this many mm per hour ... (team decision, PAGASA yellow warning).'),
  ('caution_rain_hours',   2,    '... for this many hours (team decision).'),
  ('clear_wind',           39,   'All-clear only when wind is below this many km/h (UC12).'),
  ('clear_rain',           7.5,  'All-clear only when rain is below this many mm per hour (UC12).'),
  ('early_harvest_share',  0.15, 'Early-harvest window = last 15% of the harvest time; "Harvest early if mature" at 85% (UC12, UC17).'),
  -- Team decision 5 Dec 2026 (UC9): the planting check looks at the 7-day forecast;
  -- the harvest check looks for a storm in the next 3 days, like the storm alerts (UC12).
  ('planting_window_days', 7,    'Days of forecast used by the planting check (UC9).'),
  ('harvest_window_days',  3,    'Days ahead the harvest check looks for a storm (UC9, same as storm alerts).');

-- ---------------------------------------------------------------------------
-- Usual season months (used by the Season Check Service to make season_periods)
-- Standard Philippine pattern: rainy June–November, dry December–May,
-- and the cool dry season (Amihan) December–February.
--
-- LIMITATION (mention in the paper): Cebu is not uniform. South of a Tuburan–Carmen line
-- is climate Type III (seasons not very pronounced; relatively dry November–April), while
-- northern Cebu, Bantayan and Camotes are Type IV (rain spread through the year).
-- The prototype uses one set of months for the whole province.
-- ---------------------------------------------------------------------------
insert into public.season_months (province, season_type, start_month, end_month) values
  ('Cebu', 'rainy', 6, 11),
  ('Cebu', 'dry',  12, 5),
  ('Cebu', 'cool', 12, 2);

-- ---------------------------------------------------------------------------
-- Locations for the demo (10 towns: north, south and mountain areas)
-- psgc_code: PSA PSGC (10-digit codes, checked against psgc.cloud on 5 Dec 2026).
--   Cebu City is a highly urbanized city with its own code (07306...), but PSA lists it under Cebu.
-- latitude/longitude: Open-Meteo geocoding API (same provider as the weather data).
-- ---------------------------------------------------------------------------
insert into public.locations (psgc_code, province, city_municipality, location_type, latitude, longitude) values
  ('0730600000', 'Cebu', 'City of Cebu',    'City',         10.31672, 123.89071),
  ('0702250000', 'Cebu', 'City of Talisay', 'City',         10.24472, 123.84944),
  ('0702232000', 'Cebu', 'Minglanilla',     'Municipality', 10.24498, 123.79640),
  ('0702234000', 'Cebu', 'City of Naga',    'City',         10.20898, 123.75800),
  ('0702214000', 'Cebu', 'City of Carcar',  'City',         10.10610, 123.64020),
  ('0702251000', 'Cebu', 'City of Toledo',  'City',         10.37730, 123.63860),
  ('0702223000', 'Cebu', 'Danao City',      'City',         10.52083, 124.02722),
  ('0702211000', 'Cebu', 'City of Bogo',    'City',         11.05170, 124.00550),
  ('0702210000', 'Cebu', 'Barili',          'Municipality', 10.11500, 123.51030),
  ('0702222000', 'Cebu', 'Dalaguete',       'Municipality',  9.76120, 123.53490);

-- ---------------------------------------------------------------------------
-- Crops (first pass; team data 5 Dec 2026. days_to_harvest from DA/BPI guides)
--
-- TODO(team): placeholders to replace with real values:
--   * max_rainfall for every crop (50 / 30 mm per day are placeholders)
--   * Mustard ideal temperature (18–22 °C is borrowed from Pechay)
-- Still to add later: tomato, ampalaya, sitaw, squash, sweet potato, cassava, mungbean,
-- peanut (check each in the BPI production guides, buplant.da.gov.ph).
-- "on conflict do nothing": running this file again does not add the crops twice.
-- ---------------------------------------------------------------------------
insert into public.crops
  (name_english, name_filipino, name_cebuano, crop_type, best_season, planting_season_start, days_to_harvest, ideal_temp_min, ideal_temp_max, max_rainfall)
values
  ('White corn', 'Mais',    'Mais',    'Cereals',    'Both', 5,  105, 25, 33, 50),  -- matures at 105–108 days; rainfall placeholder
  ('Eggplant',   'Talong',  'Talong',  'Vegetables', 'Both', 6,  70,  21, 29, 50),  -- 60–80 days after transplanting; rainfall placeholder
  ('Okra',       'Okra',    'Okra',    'Vegetables', 'Both', 6,  55,  20, 30, 50),  -- flowers 40–75 days, pick 4–6 days later; rainfall placeholder
  ('Pechay',     'Pechay',  'Petsay',  'Vegetables', 'Dry',  12, 35,  18, 22, 30),  -- 30–45 days; rainfall placeholder
  ('Mustard',    'Mustasa', 'Mustasa', 'Vegetables', 'Both', 6,  30,  18, 22, 30)   -- 25–30 days; temperature borrowed from Pechay, rainfall placeholder
on conflict do nothing;

-- Accounts (the Master Admin for each team member, and the demo farmer Jose Potracio)
-- are created through Supabase Auth with a phone number, so they are added later,
-- after the Supabase project is set up.
