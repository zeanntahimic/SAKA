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
-- Crops: the team's list of 20 (7 Dec 2026; the first four were added 5 Dec 2026).
-- Mustard was in the first list and removed 7 Dec 2026 at the team's request.
-- days_to_harvest from DA/BPI guides.
--
-- TODO(team): placeholders to replace with real values:
--   * max_rainfall for every crop (50 / 30 mm per day are placeholders)
--   * Rice ideal temperature: the team list says "up to 35 °C" with no minimum. SAKA needs
--     both or neither, so both are empty for now (planting check not available for Rice).
--   * Alugbati, Garlic, Cassava have no ideal temperature in the team list (planting check
--     not available for them).
-- TODO(native speaker): the Filipino and Cebuano names of the 16 crops added 7 Dec 2026 were
-- filled in by Claude with common names; check them: Lettuce (Litsugas / Letsugas),
-- Alugbati, Cowpea (Paayap / Paayap), String beans (Sitaw / Batong), Mungbean (Monggo /
-- Balatong), Ampalaya (Ampalaya / Paliya), Tomato (Kamatis), Cabbage (Repolyo), Squash
-- (Kalabasa), Carrot (Karot), Garlic (Bawang / Ahos), Potato (Patatas), Rice (Palay / Humay),
-- Sweet potato (Kamote), Taro (Gabi), Cassava (Kamoteng kahoy / Balanghoy).
-- Mungbean is listed as Cereals because the team list says so.
-- "on conflict do nothing": running this file again does not add the crops twice.
-- ---------------------------------------------------------------------------
insert into public.crops
  (name_english, name_filipino, name_cebuano, crop_type, best_season, planting_season_start, days_to_harvest, ideal_temp_min, ideal_temp_max, max_rainfall)
values
  ('White corn', 'Mais',    'Mais',    'Cereals',    'Both', 5,  105, 25, 33, 50),  -- matures at 105–108 days; rainfall placeholder
  ('Eggplant',   'Talong',  'Talong',  'Vegetables', 'Both', 6,  70,  21, 30, 50),  -- 60–80 days after transplanting; max temp 30 (crop database PDF, 9 Dec 2026); rainfall placeholder
  ('Okra',       'Okra',    'Okra',    'Vegetables', 'Both', 6,  60,  20, 30, 50),  -- 60 days (crop database PDF, 9 Dec 2026); rainfall placeholder
  ('Pechay',     'Pechay',  'Petsay',  'Vegetables', 'Dry',  12, 35,  18, 22, 30),  -- 30–45 days; rainfall placeholder
  -- Added 7 Dec 2026 (team list). Rainfall values are placeholders.
  ('Lettuce',      'Litsugas',       'Letsugas',  'Vegetables', 'Dry',   11, 30,  16,   21,   30),
  ('Alugbati',     'Alugbati',       'Alugbati',  'Vegetables', 'Rainy', 6,  40,  null, null, 50),
  ('Cowpea',       'Paayap',         'Paayap',    'Vegetables', 'Dry',   3,  60,  22,   30,   30),
  ('String beans', 'Sitaw',          'Batong',    'Vegetables', 'Both',  5,  60,  20,   35,   50),
  ('Mungbean',     'Monggo',         'Balatong',  'Cereals',    'Both',  5,  65,  20,   30,   50),
  ('Ampalaya',     'Ampalaya',       'Paliya',    'Vegetables', 'Both',  10, 70,  20,   35,   30),
  ('Tomato',       'Kamatis',        'Kamatis',   'Vegetables', 'Dry',   11, 85,  21,   24,   30),  -- 25–30 days seedling + 55–65 after transplanting
  ('Cabbage',      'Repolyo',        'Repolyo',   'Vegetables', 'Dry',   11, 75,  18,   20,   30),
  ('Squash',       'Kalabasa',       'Kalabasa',  'Vegetables', 'Both',  6,  85,  18,   30,   50),
  ('Carrot',       'Karot',          'Karot',     'Root crops', 'Dry',   10, 90,  15,   21,   30),
  ('Garlic',       'Bawang',         'Ahos',      'Root crops', 'Dry',   10, 110, null, null, 30),
  ('Potato',       'Patatas',        'Patatas',   'Root crops', 'Dry',   11, 110, 15,   20,   30),
  ('Rice',         'Palay',          'Humay',     'Cereals',    'Both',  6,  110, null, null, 50),  -- team: "up to 35 °C", no minimum
  ('Sweet potato', 'Kamote',         'Kamote',    'Root crops', 'Both',  6,  120, 25,   30,   50),
  ('Taro',         'Gabi',           'Gabi',      'Root crops', 'Rainy', 6,  150, 27,   29,   50),
  ('Cassava',      'Kamoteng kahoy', 'Balanghoy', 'Root crops', 'Both',  6,  270, null, null, 50)
on conflict do nothing;

-- Accounts (the Master Admin for each team member, and the demo farmer Jose Potracio)
-- are created through Supabase Auth with a phone number, so they are added later,
-- after the Supabase project is set up.

-- ---------------------------------------------------------------------------
-- Crop photos (9 Dec 2026, from the team's SAKA Crop Database, sheet Crop_photos).
-- The files are in app/assets/crops/ and must also be uploaded to the public Storage bucket
-- "crop-photos". All from Wikimedia Commons; CC BY / CC BY-SA photos name the author.
-- Not added yet: Rice (the chosen photo is wheat), Cabbage (it shows a diseased head),
-- Cowpea (its credit is for a different photo of dried beans).
-- ---------------------------------------------------------------------------
update public.crops as c set photo = p.photo, photo_source = p.photo_source
from (values
  ('Alugbati',     'alugbati.jpg',    'Judgefloro, CC0, Wikimedia Commons'),
  ('Ampalaya',     'ampalaya.jpg',    'Jasper Greek Golangco, Copyrighted free use, Wikimedia Commons'),
  ('Lettuce',      'lettuce.jpg',     'Geographer, CC BY 1.0, Wikimedia Commons'),
  ('Pechay',       'pechay.jpg',      'Judgefloro, CC0, Wikimedia Commons'),
  ('Taro',         'taro.jpg',        'David Monniaux, CC BY-SA 3.0, Wikimedia Commons'),
  ('Carrot',       'carrot.jpg',      'Laisha np, CC BY-SA 4.0, Wikimedia Commons'),
  ('Cassava',      'cassava.jpg',     'David Monniaux, CC BY-SA 3.0, Wikimedia Commons'),
  ('Eggplant',     'eggplant.jpg',    'Azreey, CC BY-SA 4.0, Wikimedia Commons'),
  ('Garlic',       'garlic.jpg',      'Thamizhpparithi Maari, CC BY-SA 4.0, Wikimedia Commons'),
  ('Mungbean',     'mungbean.jpg',    'Ivar Leidus, CC BY-SA 4.0, Wikimedia Commons'),
  ('Okra',         'okra.jpg',        'ArionStar, CC0, Wikimedia Commons'),
  ('Potato',       'potato.jpg',      'Forest and Kim Starr, CC BY 3.0 US, Wikimedia Commons'),
  ('String beans', 'sitaw.jpg',       'Vis M, CC BY-SA 4.0, Wikimedia Commons'),
  ('Squash',       'squash.jpg',      'Obsidian Soul, CC0, Wikimedia Commons'),
  ('White corn',   'whitecorn.jpg',   'wstoakLL, public domain, Wikimedia Commons'),
  ('Sweet potato', 'sweetpotato.jpg', 'Shark2025, CC BY-SA 4.0, Wikimedia Commons'),
  ('Tomato',       'tomato.jpg',      'Luigi Chiesa, CC BY-SA 3.0, Wikimedia Commons')
) as p(name_english, photo, photo_source)
where c.name_english = p.name_english and c.photo is null;

-- ---------------------------------------------------------------------------
-- English "How to grow" text (9 Dec 2026, column description_english, migration
-- 20261209000000): the plain, farmer-friendly description from the team's SAKA Crop Database
-- (sheet Descriptions). Lettuce, Potato, Sweet potato and White corn had no guide, so their text
-- is the dataset's short description. description_cebuano is still empty (needs a translator).
-- ---------------------------------------------------------------------------
update public.crops as c set description_english = d.text
from (values
  ('Alugbati', 'Alugbati is a heat-loving climbing vine with heart-shaped leaves. Its young shoots and leaves are cooked in soups and stews and taste like spinach. It is rich in fiber and folate.'),
  ('Ampalaya', 'Ampalaya is a fast-growing climbing vine with bumpy green fruits that taste bitter. It grows well in sunny, low areas and can be planted all year. The fruits and young shoots are cooked as vegetables and are rich in vitamin C and folate.'),
  ('Cabbage', 'Cabbage is a leafy vegetable that forms a round, firm head. It grows best in cool, moist weather and sandy loam soil. It is eaten fresh or cooked, and is rich in vitamin C.'),
  ('Carrot', 'Carrot is a root vegetable that grows best in cool highlands. It needs deep, loose, sandy loam soil and regular watering. It is cooked or eaten raw and is rich in vitamin A.'),
  ('Cassava', 'Cassava is a hardy root crop planted from stem cuttings. It grows in poor soil and irregular rainfall but needs well-drained land. The roots are eaten, dried into chips, or made into flour and starch.'),
  ('Cowpea', 'Cowpea is a hardy bean plant that tolerates drought and grows well in sandy soil. Its pods are eaten as a vegetable and its seeds as dried beans. It is rich in potassium, calcium and vitamins.'),
  ('Eggplant', 'Eggplant is a popular vegetable with purple fruits that can be planted all year. It grows best in warm weather and well-drained soil. The young fruits are fried, roasted, or cooked in dishes like pinakbet, and are high in fiber.'),
  ('Garlic', 'Garlic is a bulb crop grown in the dry season. It does best in cool weather early on and dry weather when the bulbs ripen. The cloves are used for cooking and as a condiment.'),
  ('Lettuce', 'The most popular salad vegetable, a leafy crop of the sunflower family. It prefers cool weather, so in the Philippines it is grown mostly in cooler areas.'),
  ('Mungbean', 'Mungbean is a warm-season bean that grows well in the dry season and in sandy loam soil. It matures in 60 to 70 days. The seeds are cooked in soups and porridge or sprouted as togue, and are rich in protein.'),
  ('Okra', 'Okra is a tall, warm-season vegetable grown for its tender green pods. It likes warm weather and well-drained soil, and the pods are picked every 2 to 3 days once it flowers.'),
  ('Pechay', 'Pechay is a fast-growing leafy vegetable that grows best in loose, fertile soil with plenty of organic matter. It is ready to harvest 3 to 4 weeks after transplanting.'),
  ('Potato', 'A highland crop grown mainly in cooler mountain areas. In the lowlands it grows only in the cool months of November to February; varieties like Igorota mature in 110 days.'),
  ('Rice', 'Rice (palay) is the country''s main staple grain, raised as seedlings and transplanted or sown directly. How long a variety takes to mature is decided mostly by the length of its vegetative stage; flowering to ripening takes about 65 days.'),
  ('Squash', 'Squash (kalabasa) is a creeping vine grown for its fruits. It likes a dry, warm climate and well-drained soil. Female flowers set fruit better when pollinated by hand in the early morning.'),
  ('String beans', 'String beans (sitaw) are grown for their long green pods, either as bush or pole (climbing) types. They grow in most well-drained soils all year and are picked young, twice a week.'),
  ('Sweet potato', 'A staple root crop used for food, flour, starch and feed. It needs well-drained soil, since cuttings rot when waterlogged for over a day, and is harvested 3 to 4 months after planting.'),
  ('Taro', 'Taro (gabi) is a root crop whose leaves and corms are both eaten. Clean, disease-free planting materials can be produced in the laboratory by tissue culture and then planted in the field.'),
  ('Tomato', 'Tomato is a popular fruit vegetable that likes cool, dry weather and well-drained soil. Seedlings are raised first, transplanted at 25 to 30 days, and fruits are picked from about 55 to 65 days after transplanting.'),
  ('White corn', 'Corn grown mainly as food. White corn is a common rice substitute in parts of the Visayas and Mindanao.')
) as d(name_english, text)
where c.name_english = d.name_english and c.description_english is null;
