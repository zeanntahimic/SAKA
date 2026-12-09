# CLAUDE.md — SAKA working prototype

Read this whole file before writing code. It is the single source of context for building the SAKA app prototype.
When something here is unclear or missing, check the Lucid diagrams (links below) and ask the team. Do not invent rules.

## 0. Working with the team

- Team: Tiffany Trish N. Lalata (team representative), Zeann James A. Tahimic, Erica May V. Nebrida, Cielo Louise H. Habalo. Faculty-in-charge: Ziedell Alexander C. Figueroa (CMSC 128, UP Cebu).
- We are still beginners in programming. Explain what you are doing in plain language, work in small steps, and tell us which files you created or changed and why.
- Ask before big decisions (installing tools, adding libraries, changing folder structure). Do not add features that are not in this file.
- Keep class, attribute and method names close to the Lab 8 class diagram, so the code and the lab documents stay connected.
- Lab PDFs are in `docs/`. The Final Project Documentation is the newest; Lab 7 still has old PAGASA text that is no longer used.

## 1. What SAKA is

SAKA is a mobile farming app for **smallholder farmers in Cebu, Philippines** (CMSC 128 project, UP Cebu, Team SAKA).
It helps farmers decide what to plant, track planted crops until harvest, and get timely weather, harvest and planting-season alerts
(push, plus free SMS for subscribers). Admins (invited agriculture representatives) manage the crop database and review
crop suggestions. The Master Admin (a SAKA team member) invites and verifies admins, reviews/undoes crop changes, and sees usage statistics.

- **Languages:** English and Cebu-Bisaya (Cebuano). Every screen, crop name, description, push and SMS follows the user's language.
  Exception: AI planting plans are always in English for now (`plan_language = 'English'`).
- **Text size:** Normal or Large (user setting).
- **Audience:** many farmers are not used to passwords, email or complex apps: large buttons (≥44 px targets), clear labels, short text.
- **Login:** phone number + 6-digit OTP by SMS. No passwords, no email.
- **Sample person name** for seed/demo data: **Jose Potracio**.

## 2. Sources of truth and links

Priority when sources disagree: **Lucid Main chart (labs) > wireframes > old Figma prototype**.

| What | Link | Notes |
|---|---|---|
| Main Lucid chart (all labs) | https://lucid.app/lucidchart/d6e310cf-06d5-40ea-9866-e47079085937/edit | Pages 1–21, 23–36: state diagrams per class (page 22 "PAGASA Warning" is **no longer used**). Pages 37–53: sequence diagrams UC1–UC17. Page 80: software architecture. Page 81: component tree. Pages 83–110: Lab 12 component designs. Page 111: ERD. |
| Lab 8 class diagram (packages) | https://lucid.app/lucidchart/9c38d543-54f2-46de-af42-0cc03cbd5d88/edit | Class/package diagram |
| Lab 8 classes (older copies) | https://lucid.app/lucidchart/de4cda25-6177-48d4-8e07-1b1866d27dfc/edit, https://lucid.app/lucidchart/ef55e4dc-4d97-4143-bcfd-59fafb4fb122/edit | Older; may still list the removed PAGASA Warning class. Ignore anything about PAGASA warnings. |
| Wireframes (Figma, current UI reference) | https://www.figma.com/design/eRtNquaSlZtnfnoUQofHhx | Low-fidelity, grayscale. PNG exports are in `docs/wireframes/` next to this file. |
| Old high-fidelity draft (Figma "SAKA-Draft") | https://www.figma.com/design/rIi4mvcFTQVfc9nSi9XgOa | **Outdated.** Use only for visual style ideas. Known wrong content: sample name "Mang Lito" (use Jose Potracio), a Filipino language chip (only English and Cebu-Bisaya), "Signal No. 2" wording (SAKA uses its own thresholds, not PAGASA signals), old crop filters. It has no Crop Calendar screen. |
| Weather API | https://open-meteo.com/ | Free, no key. |

Diagram PNGs in `docs/diagrams/`: `erd.png`, `architecture.png`, `component_tree.png`.

## 3. Tech stack (decided)

| Part | Choice | Why |
|---|---|---|
| Mobile app | **Expo (React Native) + TypeScript + Expo Router** | One codebase, test on Android phones with Expo Go |
| Backend logic | **Python 3.11+ with FastAPI** | Business rules, weather rule engine, scheduler, AI, notifications, reports |
| Data handling | **Supabase** (Postgres, Auth phone OTP, Storage, Row Level Security) | Database from the ERD, roles, crop photos. The Python backend uses `supabase-py` with the **secret key** (`sb_secret_...`, in `backend/.env`); the app uses `supabase-js` with the **publishable key** (`sb_publishable_...`) for simple reads/saves allowed by RLS and the grants in `supabase/migrations/*_grants.sql`. Do not use the legacy anon/service_role keys. Backend runs on Python 3.12 (`backend/.venv`, made with `/opt/homebrew/bin/python3.12`) |
| Scheduled jobs | **APScheduler** inside the FastAPI service | 6:00 AM reminders, daily season check, storm checks, auto-clear, daily statistics |
| Weather | **Open-Meteo** forecast API (hourly `wind_speed_10m`, `precipitation`, `temperature_2m`, 7 days, by latitude/longitude, timezone Asia/Manila) | |
| AI planning | **Qwen** via Alibaba Cloud Model Studio (first, once its account is activated; 8 Dec 2026: OpenRouter withdrew its free Qwen), then **NVIDIA Nemotron 3 Ultra** free on OpenRouter (`nvidia/nemotron-3-ultra-550b-a55b:free`, slow: 40-75 s) and **Gemma** via Google AI Studio (backup when Qwen fails or hits its daily limit), called only from the backend with `httpx` (both use the OpenAI chat format; no extra library) | Team decision 7 Dec 2026. Keys and model names in `backend/.env` (`ALIBABA_API_KEY`, `ALIBABA_MODEL`, `ALIBABA_URL`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `GOOGLE_AI_API_KEY`, `GOOGLE_AI_MODEL`); change the provider in `services/ai_planning_connector.py` only |
| Offline | **expo-sqlite** | Offline crop library, Saved Crops, My Crops, calendar dates |
| Push | **Expo Notifications** (Expo push service, called from the backend) | Needs a development build: Expo Go on Android has no push since SDK 53 (team decision 6 Dec 2026: Alerts screen until then) |
| SMS | **SMSGate** ("SMS Gateway for Android", sms-gate.app), the Android-to-SIM SMS gateway of Lab 11, called from `services/sms.py` with `httpx`. `SMS_MODE` in `backend/.env`: `cloud` (default, SMSGate cloud server), `local` (gateway phone on the same Wi-Fi) or `mock` (nothing sent, only logged and saved). Switching = `.env` change + backend restart | Team decision 8 Dec 2026. Credentials only in `backend/.env` (`SMS_CLOUD_*`, `SMS_LOCAL_*`), never in code or logs |
| Reports | `reportlab` (PDF) and `csv` (CSV) in Python | |
| i18n | **i18next / react-i18next**, files `en.json` and `ceb.json` | |
| Time zone | Everything in **Asia/Manila** | |

### Architecture (Lab 11: Layered Architecture, keep it)
Five layers, mostly closed (each layer talks to the one next to it); the **Service Layer is open** for simple record reads/saves.

1. **Presentation** (Expo app): Guest Interface, Farmer App, Admin App, Master Admin Dashboard.
2. **Business** (FastAPI routers + modules): Role and Access Control on top, then 6 subsystems:
   User Account Management, Crop Information Management, Crop Tracking and Calendar, Usage Statistics, Alerts and Notifications, Weather-Based Planning.
3. **Service**: OTP and Verification, Offline Library Sync, Report (PDF/CSV), Scheduler, Push Notification, SMS, Weather Rule Engine, AI Planning Connector, Weather Data, Season Check.
   Only this layer talks to external systems (AI service, Open-Meteo, SMS gateway).
4. **Data Access**: repository functions over Supabase. No subsystem touches tables directly except through these.
5. **Data**: Supabase Postgres (Account, Crop, Tracking, Statistics, Alert, Weather data).

Suggested repo layout:
```
saka/
  CLAUDE.md
  docs/wireframes/*.png  docs/diagrams/*.png
  app/                      # Expo app (SDK 58; read app/AGENTS.md before using any Expo API)
    src/app/index.tsx       # launch screen, then the role's first screen
    src/app/guest/ farmer/ admin/   # one folder per role, opened by Stack.Protected in src/app/_layout.tsx
                            # (plain folders, not (groups), so /farmer/settings and /admin/settings don't clash)
    src/state/session.tsx settings.tsx   # who is logged in (role); language + text size
    src/i18n/en.json ceb.json
    src/lib/supabase.ts (api.ts, offlineDb.ts later)
    src/components/ (AppText, BigButton, ChoiceChips, Screen, theme.ts, ...)
    .env.local              # EXPO_PUBLIC_SUPABASE_URL / _PUBLISHABLE_KEY (git-ignored)
  backend/                  # FastAPI
    main.py
    business/  (auth.py settings.py admin_accounts.py quick_tour.py crops.py suggestions.py
                saved_crops.py my_crops.py calendar.py usage.py statistics.py
                harvest_notifications.py sms_subscription.py season_alerts.py storm_alerts.py
                ai_planning.py weather_recommendation.py)
    services/  (otp.py offline_sync.py reports.py scheduler.py push.py sms.py
                weather_rules.py ai_planning_connector.py weather_data.py season_check.py)
    data/      (repositories per table)
    access.py  (role checks)
  supabase/migrations/*.sql  supabase/seed.sql
```

## 4. Roles and access (Role and Access Control)

| Role | Can do |
|---|---|
| **Guest** (no account) | Choose language, take guest tour, search/filter crops, view crop details, change language/text size, view Terms/Privacy/Help. Tapping an account-only feature (Save, Add to My Crops, Generate Planting Plan, Check Planting, My Crops, AI Planner, Calendar, Suggest a Crop, notifications) shows "what the feature offers" + Sign Up / Log In; after signing in a user who tapped Save returns to that crop. |
| **Farmer** | Everything for farmers: Saved Crops, My Crops, Crop Calendar, AI Planner, weather checks, Suggest a Crop, alerts, SMS, settings. |
| **Admin** (invited, `admin_status = 'Active'` only) | Crop Management (add/edit/hide/unhide/delete), review crop suggestions, statistics, admin notifications, settings, and all farmer features. Pending/Declined/Deactivated admins cannot open the admin dashboard. |
| **Master Admin** (one per SAKA team member, created outside the app) | Invite links, verify/decline/deactivate admins, change log with undo, statistics, reports. No Quick Tour. Every Master Admin action is recorded. Master Admin notifications cannot be turned off. |

Enforce roles in the backend (`access.py`) AND with Supabase RLS.


## 5. Fixed rules and numbers (from the labs — implement exactly)

**Authentication / OTP** (also used for changing phone number and SMS number verification)
- 6-digit OTP sent by SMS. Wrong or expired code → new OTP can be requested; **60-second wait before resending**.
- **5 wrong tries → locked for 15 minutes** (`locked_until = now + 15 min`), countdown shown. Same limits for every OTP and verification code.
- Log in with a number that has no account → "This number has no account. Please sign up."
- Farmer sign-up: phone number + farm location (province, then city/municipality from the PSGC list) + optional "Send me SMS alerts" (all three SMS types ticked by default; no second code since the number was just verified) + must accept Terms of Service and Privacy Policy. Invalid/used number → "Please enter a valid, registered mobile number". Logged in automatically after sign-up, then the farmer Quick Tour.
- Admin sign-up only via a **Master Admin invite link** (never the public sign-up page). Fields: first/last name, affiliation (e.g. Government Personnel / Non-Government Representative / Other with text box), office or organization, position, PRC number (optional), Push and SMS alert choices, responsibility checkbox. An existing farmer number can be upgraded (`upgraded_from_farmer = true`). New admin → `admin_status = 'Pending'`, waits for Master Admin; Declined keeps only the farmer role.
- Invite link: unique, **single use, expires 7 days after creation**, status Unused/Used/Cancelled/Expired. Invalid → "This invite link is invalid, expired, or already used." Only Unused links can be cancelled. Invitee leaving before finishing keeps the link Unused.

**Crops**
- Required: `name_english`, `name_filipino`, `name_cebuano`, `best_season` (Rainy, Dry, or Both), `planting_season_start` (month), `crop_type`, `days_to_harvest` (whole number > 0).
  Optional: `local_names`, `description_english`, `description_cebuano`, `ideal_temp_min`, `ideal_temp_max` (°C, min < max), `max_rainfall` (mm/day), photo (JPG/PNG ≤ 2 MB) with `photo_source`.
- Name used by another crop → "Crop already exists." Missing/invalid fields are highlighted.
- Crop types for filters: Cereals, Vegetables, Root crops, Fruits.
- Harvest time buckets (from `days_to_harvest`): 1 week, 2 weeks, 3 weeks, 1 month, more than 1 month.
- Hidden crops (`is_hidden`) disappear from search, filters and the library; they stay in My Crops; Saved Crops shows "No longer available".
- A crop that is in any farmer's My Crops **cannot be deleted** (suggest hiding). Deleting removes it from Saved Crops and saved AI plans.
- New crop → farmers get "New Crop Alert!". `days_to_harvest` changed → My Crops harvest dates recalculated, farmers notified. Two admins editing: the later one sees the latest version to review.
- Every add/edit/hide/unhide/delete goes to the **change log** (old and new details for edits); all admins get a push (they can mute `admin_crop_changes`).

**Search**
- Search by English, Filipino, Cebu-Bisaya or local names, case-insensitive ("kamatis" finds tomatoes). Name suggestions while typing.
- Filters: season (Rainy/Dry; "Both" crops appear in either), type, harvest time, combinable with or without a name. Results sorted quickest → longest harvest.
- No match → "Nothing found." (record a usage event with `search_text`). Offline → saved library with "You're offline" + last-updated date; server features show "This feature needs an internet connection".

**Saved Crops** — save once per crop (button shows "Saved"); unsave anytime. Offline access follows `offline_setting`: 'Ask me each time' (default), 'Always save offline', 'Never save offline'; not enough storage → saved without offline access.

**My Crops**
- Add with a planting date (not empty, not in the future → "Please enter a valid planting date"). Same crop can be added more than once (separate entries).
- `estimated_harvest_date = planting_date + days_to_harvest`. `early_harvest_start` = start of the **last 15%** of the harvest time.
- Date already passed → "This crop should already be ready to harvest."
- Harvest reminders: **3 days before and on the estimated harvest date, at 6:00 AM**. Several crops the same day → one combined notification; the SMS names up to three crops and says "see the app for more".
- **Auto-clear:** 23 days after the estimated harvest date, push at 6:00 AM: "Did you harvest [crop]? It will be removed from My Crops in 7 days" with buttons "Harvested" and "Keep Tracking". Keep Tracking → `auto_clear_date` = 30 days from that day. No answer by `auto_clear_date` → removed, push sent, counted as auto-cleared.
- Remove asks: "Remove this crop? Its planting date and harvest progress will be lost." Harvested is removed without asking.

**Weather rule engine (fixed rules, no AI)**
- Storm: next 3 days reach **wind ≥ 62 km/h**, or **rain ≥ 15 mm per hour for 2 hours**. Caution (team decision): **wind ≥ 39 km/h, or rain ≥ 7.5 mm per hour for 2 hours** (matches PAGASA Signal No. 1 and the yellow rainfall warning; SAKA still uses only its own thresholds on Open-Meteo data). Values live in the `app_config` table. All-clear when **wind < 39 km/h and rain < 7.5 mm/h**.
- Levels: Clear, Caution, Storm.
- Planting check (crop details, 7-day forecast): compares forecast with storm thresholds and the crop's ideal temperature and max rainfall → Recommended / Moderately Recommended / Not Recommended. Crop without ideal values → "Weather check is not available for this crop."
- Harvest check (My Crops cards only): **Recommended** = harvest date has arrived; **Moderately Recommended** = in the early-harvest window and a storm is forecast; **Not Recommended yet** = neither.
- Crop advice during a storm: "Harvest early if mature" when ≥ 85% of the harvest time has passed, else "Protect your crop".
- Results show on screen, are pushed, and sent by SMS to subscribers; recorded in `weather_checks` and usage stats.

**Forecasts** — 7-day forecast per location `psgc_code`, checked every 3 hours, **every hour while a storm alert is active**. If fetching fails, use the last saved forecast and show its date.

**Storm alerts** — users with crops in My Crops get per-crop advice; users without planted crops get an advisory that planting is not recommended. Sent right away at any hour; alerted again only if the level gets worse; all-clear when back to Clear. Only users with `weather_alerts` on.

**Seasonal planting alerts** — daily check; crops whose `planting_season_start` month begins today (the 1st). Uses the 7-day forecast: Clear → "good time to plant", Caution → "plant with care", Storm → "wait before planting". Several crops combined into one alert per user; 6:00 AM push to users with `planting_season_updates` on; SMS under 160 chars names up to three crops + "see the app for more".

**Seasons** — season bands: rainy, dry, cool (Amihan), from the **usual season months built into the app** (by month, per province). Not reached yet → shown as "Expected". Team decision for Cebu (table `season_months`): **rainy June–November, dry December–May, cool (Amihan) December–February**. Limitation: one set of months for the whole province, although southern Cebu is climate Type III and northern Cebu, Bantayan and Camotes are Type IV.

**Notifications** — types: harvest reminder, season alert, storm alert/all-clear, weather check result, New Crop Alert, suggestion result, admin alerts, SMS failure. Per-type toggles saved right away (`notification_settings`); the app shows one switch for all types (team decision 8 Dec 2026, `docs/changes-from-labs.md` C24). Farmer types: harvest_reminders, weather_alerts, planting_season_updates, new_crop_alerts, suggestion_results; admins also admin_crop_changes, admin_undone_changes, admin_new_suggestions. `harvest_reminders` also covers changed harvest dates and the auto-clear warning. The rejected-suggestion pop-up shows even if suggestion_results is off. Each notification has `open_target` (screen to open).

**SMS** — free, optional; SAKA does not charge. Types: weather_alerts, planting_season_updates, harvest_reminders. Can be the account number or another number (e.g. a parent's phone), verified with a code. Under 160 chars incl. "Reply STOP to stop", in the user's language; too long → short summary asking to open the app. Failed send → **retry every 30 minutes, up to 3 tries**; then push + in-app banner: "We couldn't text you this alert. Please check that your phone is on and has a signal, your inbox is not full, and your number is still active." STOP reply unsubscribes that number, sends one confirmation SMS, and pushes the account holder. Turning off all types asks to confirm unsubscribing. Changing the account number moves SMS only if alerts went to the old account number.

**Suggest a Crop** — farmer must be logged in; crop name required (notes optional: crop type or season). Checks English, Filipino, Cebu-Bisaya and local names: already in database → shows the crop (hidden: "not available right now"); already suggested → "This crop has already been suggested." Else status Pending. Admin approves → admin adds it via Crop Management, farmer gets a push that opens the new crop. Admin rejects (optional reason) → pop-up at the farmer's next app open, blocks until "Noted!", then the suggestion is deleted.

**AI Planning Assistant** — sends `best_season`, `days_to_harvest` and the 7-day forecast for the farm location to the AI. Plan text: when to plant, what to do, expected harvest date, in simple words, English. Shows forecast date and created date and: "This plan was made by AI. Check with your Municipal Agriculture Office before acting on it." Failure → "Plan could not be generated. Please try again." "Generate New Plan" replaces the old plan. "Plan Another Crop" opens crop search. No plans → "No saved plans yet."

**Crop Calendar** — logged-in farmers and admins only. Month view, today highlighted. My Crops crops each in their own color: planting date, early-harvest window, harvest date. Saved Crops: planting season starts. Season bands: rainy, dry, cool (Amihan). Legend. More than 3 events on a day: first 3 and "+N more". No crops: seasons only + "Add crops to My Crops to see their planting and harvest dates here". Filters by crop, event type, season (stay until "Clear all"; no match → "No events for these filters this month."). Upcoming list: next 30 days grouped This Week / Next Week / Later, with a summary like "3 crops ready to harvest this week"; empty → "Nothing coming up in the next 30 days." Tapping an event opens the My Crops entry or crop details; offline and not saved → "This crop is not saved on your phone." Offline → "You're offline. Calendar last updated on [date]." Calendar sends no notifications of its own.

**Settings** — one screen with large buttons/toggles in this order: Notifications, SMS Alerts, My Location, Offline Library, Language, Text Size, Account, and Terms, Privacy Policy, Help (Help has FAQs, team contacts, "Replay Quick Tour"). Guests see only Language, Text Size, Terms/Privacy/Help. Account: change phone number (OTP, same limits), log out (confirm; clears offline library and saved lists from the phone), delete account (confirm, explains what is deleted; past actions kept only as anonymous totals; admin deletion notifies Master Admin). Admins can edit profile (Master Admin notified).

**Offline Library** — downloaded at login; syncs only crops added/changed/hidden/deleted since `last_updated` when back online. Settings shows storage used and free space, each Saved/My Crops crop with size and "Available offline" toggle, "Remove all" (confirm). Logging out clears it.

**Quick Tour** — one per role: guest (search bar, filters, crop list, crop details; last step offers "Sign Up" or "End Tour"; once per device), farmer (dashboard, Saved Crops, My Crops, AI Planner, Check Planting/Harvest, Suggest a Crop, Settings; steps seen in the guest tour left out), admin (dashboard, Crop Management, suggested crops, Statistics, admin notifications, Settings; after first approved login). "Next" and "Skip" on every step; replay from Settings › Help. Master Admin has none.

**Usage statistics (privacy)** — record events: crop view, search with no results (only then `search_text`), save, add to My Crops, harvested, removed, auto-cleared, weather check, planting plan; with crop_id, psgc_code (city/municipality), date. No names or phone numbers. Totals updated once a day (6:00 AM) and again each time the Statistics page or a report is opened (team decision 9 Dec 2026, C34); **counts below 5 shown as "fewer than 5"**. Filters: this week, this month, this year, all time; by city/municipality; per-crop details. "No data for this period yet." Export PDF or CSV, same privacy rules.

**Master Admin** — dashboard lists every admin (name, office, position, status Active/Pending/Declined/Deactivated) and a "Get Invite Link" button. Verify → Active + push to the admin. Decline → Declined, push, keeps farmer role. Deactivate (optional reason, confirm) → logged out, notified, blocked from admin dashboard, back to farmer account; past changes stay in the log. Change log: newest first; admin, action, crop, date/time; edits show old and new; only Master Admin sees it. Undo (optional reason, confirm): added crop removed (rejected if in a farmer's My Crops), edited crop gets old details back, deleted crop restored, hide/unhide reversed; harvest dates recalculated if days_to_harvest changed; undo is recorded and all admins notified with the reason.


## 6. Data model (Lab 12 ERD, Lucid page 111 — build the Supabase schema from this)

PK = primary key, FK = foreign key. "List<…>" fields can be Postgres arrays/JSONB or join tables (your choice; keep the names).
Use Supabase Auth for the phone login and link `users.user_id` to the auth user; the OTP fields below then mirror Supabase's own limits (enforce 60 s / 5 tries / 15 min in the backend).

| Table | Fields |
|---|---|
| D1 `users` | PK user_id; phone_number*; role* (guest not stored; 'farmer','admin','master_admin'); otp_code; otp_expires_at; wrong_otp_tries; locked_until; created_at*; FK psgc_code; language ('English'/'Cebu-Bisaya'); text_size ('Normal'/'Large'); offline_setting; tour_seen; terms_accepted; first_name; last_name; affiliation; office_or_organization; position; prc_number; admin_status ('Pending','Active','Declined','Deactivated'); FK invite_id; responsibility_accepted; upgraded_from_farmer; FK verified_by; FK deactivated_by; deactivation_reason |
| D2 `invite_links` | PK invite_id; link_code*; invitee_name; invitee_office; invitee_position; FK created_by*; created_at*; expires_at*; status* ('Unused','Used','Cancelled','Expired'); FK cancelled_by |
| D3 `crops` | PK crop_id; name_english*; name_filipino*; name_cebuano*; local_names (list); description_english (added 9 Dec 2026, C33); description_cebuano; crop_type*; best_season*; planting_season_start* (month number); days_to_harvest*; ideal_temp_min; ideal_temp_max; max_rainfall; photo; photo_source; is_hidden; last_updated |
| D4 `crop_suggestions` | PK suggestion_id; FK farmer_id*; crop_name*; notes; status* ('Pending','Approved','Rejected'); rejection_reason; FK reviewed_by; submitted_at*; FK crop_id (set when approved) |
| D5 `change_log` | PK log_id; FK admin_id*; FK crop_id*; action* ('add','edit','hide','unhide','delete','undo'); old_details; new_details; changed_at*; FK undone_by; undo_reason |
| D6 `saved_crops` | PK saved_id; FK user_id*; FK crop_id*; saved_at*; available_offline |
| D7 `my_crops` | PK entry_id; FK user_id*; FK crop_id*; planting_date*; estimated_harvest_date*; early_harvest_start; auto_clear_date; status*; available_offline |
| D8 `offline_library` | PK library_id; FK user_id* (one per user); crops (list); storage_used; free_space; last_updated |
| D9 `calendar_events` | PK event_id; FK user_id*; FK crop_id*; event_type* ('planting date','early-harvest window','estimated harvest date','planting season start'); start_date*; end_date; color |
| D10 `season_periods` | PK season_id; province; season_type* ('rainy','dry','cool'); start_date*; end_date* |
| D11 `locations` | PK psgc_code; province*; city_municipality*; location_type; latitude*; longitude*; storm_alert_level ('Clear','Storm') |
| D12 `weather_forecasts` | PK forecast_id; FK psgc_code*; retrieved_at*; hourly_wind (list); hourly_rain (list); hourly_temperature (list); source |
| D13 `weather_checks` | PK check_id; FK user_id*; FK crop_id*; FK entry_id (harvest checks); check_type* ('planting','harvest'); result*; forecast_date; checked_at* |
| D14 `planting_plans` | PK plan_id; FK user_id*; FK crop_id*; plan_text*; expected_harvest_date; forecast_date; created_at* |
| D15 `notifications` | PK notification_id; FK user_id*; notification_type*; message*; send_time; status* ('Scheduled','Sent'); open_target; source_type; source_id |
| D16 `notification_settings` | PK/FK user_id; harvest_reminders; weather_alerts; planting_season_updates; new_crop_alerts; suggestion_results; admin_crop_changes; admin_undone_changes; admin_new_suggestions (all bool, default on) |
| D17 `harvest_reminders` | PK reminder_id; FK entry_id*; reminder_type* ('3 days before','on the date'); send_date*; status* |
| D18 `season_alerts` | PK alert_id; FK psgc_code*; crops (list); advice_level* ('Clear','Caution','Storm'); sent_date |
| D19 `storm_alerts` | PK alert_id; FK psgc_code*; alert_level*; alert_type* ('storm alert','advisory','all-clear'); alerted_at* |
| D20 `sms_subscriptions` | PK subscription_id; FK user_id*; phone_number*; is_active*; weather_alerts; planting_season_updates; harvest_reminders; subscribed_at; verify_code; code_sent_at; wrong_code_tries; locked_until |
| D21 `sms_messages` | PK sms_id; FK subscription_id*; message*; language; tries; status* ('Sent','Failed'); sent_at |
| D22 `quick_tours` | PK tour_id; tour_role* ('guest','farmer','admin'); steps (list); current_step; is_seen |
| D23 `usage_events` | PK event_id; FK crop_id; FK psgc_code; event_type*; search_text; event_date* (no user id: anonymous) |
| (added) `push_tokens` | PK token_id; FK user_id*; token* (unique); created_at* (Expo push token per phone; not in the Lab 12 ERD, added 6 Dec 2026) |
| D24 `usage_statistics` | PK stats_id; period*; location_filter; crop_totals; no_result_searches; farmers_per_location; subscribers_per_location; updated_at |

`*` = NOT NULL. Key relationships: users 1–many saved_crops, my_crops, calendar_events, planting_plans, weather_checks, notifications, crop_suggestions; users 1–1 notification_settings and offline_library; my_crops 1–many harvest_reminders; locations 1–many users, weather_forecasts, storm_alerts, season_alerts; crops 0..1–0..1 crop_suggestions ("became"); users self-references verified_by / deactivated_by; invite_links 0..1–0..1 users ("signed up with").

Seed data (`supabase/seed.sql`): thresholds, Cebu season months and 10 demo locations (PSA PSGC codes, Open-Meteo coordinates) and the team's 20 crops (list of 7 Dec 2026, loaded in Supabase the same day; Mustard from the first list was removed) are filled in. Placeholders still to replace: `max_rainfall` for every crop, Rice's ideal minimum (team gave only "up to 35 °C", so both are empty); Alugbati, Garlic and Cassava have no ideal temperature. The Filipino/Cebuano names of the 16 new crops were filled in by Claude and need a native speaker's check (list in `seed.sql`). Still needed from the team: one Master Admin account per team member. For demos use the sample farmer **Jose Potracio**.

## 7. State machines (Lucid pages 1–36) — main states to implement

- **User:** Logging in ↔ Locked (5 wrong OTPs, 15 min) → Dashboard (by role) → Editing phone number / Confirming log out → Logging out.
- **Admin account:** Opening invite link → Signing up → Waiting for Approval (Pending) → Active (Quick Tour first) / Declined; Active → Deactivated.
- **Invite link:** Generating → Unused → Used / Cancelled / Expired.
- **Crop:** Adding → Visible ↔ Updating; Visible ↔ Hidden; Visible → Deleted (only if in no My Crops); Removed by Undo.
- **Crop suggestion:** Entering → Checking → Showing Existing Crop / Already Suggested / Pending → Approved / Rejected → Acknowledged (deleted).
- **Saved crop:** Saving → Saved ↔ Setting Offline Access / Unavailable (hidden) → Unsaving / Removed by Crop Deletion.
- **My Crop entry:** Adding → Growing → In Early-Harvest Window → Ready to Harvest → Auto-Clear Warning → Keeping Track / Harvested / Auto-Cleared; Removed anytime.
- **Weather forecast:** Fetching → Saved ↔ Outdated; fetch fails → Using Last Saved Forecast.
- **Location:** Listed → Clear ↔ Storm Alert Active.
- **Notification:** Creating → Dropped (type off) / Scheduled → Sent → Opened; SMS copy failed 3× → Showing Banner.
- **SMS message:** Preparing → Sending (retry ≤3, every 30 min) → Delivered / Failed.
- **SMS subscription:** Not Subscribed → Subscribing (sign-up or Settings) → Verifying (Code Locked after 5) → Active → Changing types / Moving number / Unsubscribed / Stopped by Reply.
- **Planting plan:** Requesting → Saved ↔ Regenerating → Removed with Crop.
- **Season period:** Upcoming (Expected) → Active → Ended.
- **Scheduled check:** Waiting → Running Storm Check (3 h; 1 h during storm) / Daily Reminders (6:00 AM) / Season Check (daily) / Auto-Clear (daily) / Daily Totals → Scheduling Next Run.
- **Quick Tour:** Not Seen → Showing Step → Ending → Seen → Replaying.


## 8. Use cases (Lab 7 formal use cases; sequence diagrams on Lucid pages 37–53)

### UC1: Authentication  (Lucid sequence page 37)
The first use case covers how users create an account and log in. Since many farmers are unfamiliar with passwords and email accounts, SAKA uses a phone number and a one-time password (OTP) sent by SMS. This use case also lets invited agriculture representatives sign up as admins, and lets first-time users choose a language and try the app as guests before creating an account.
- **Actor:** Guest, Farmer, Admin, Master Admin (log in only)
- **Goal:** To let farmers create an account with their phone number and farm location, let invited agriculture representatives create admin accounts (verified by the Master Admin in Use Case 14), and let all users log in with a phone number and one-time password (OTP), and let first-time users choose a language and try the app as guests.
- **Preconditions:** (1) The user is not logged in. (2) The user has a valid, registered Philippine mobile number that can receive the OTP by SMS. (3) For admin sign-up: the user has an unused, uncancelled, unexpired invite link from the Master Admin (Use Case 14).
- **Trigger:** The farmer taps "Save" on a crop while logged out or opens Sign Up or Log In directly; an invited person opens their invite link; or a user opens the app for the first time.
- **Scenarios:** Farmer Signs Up; User Logs In (Farmer, Admin, or Master Admin); Admin Signs Up Through an Invite Link; First-Time User Opens the App
- **Exceptions:** Invalid or unregistered phone number; The phone number already has an account (farmer sign-up; in admin sign-up, an existing farmer account can be upgraded); Phone number has no account (log in); Invalid or expired OTP; Required details missing; Terms of Service and Privacy Policy not accepted; Invite link invalid, already used, cancelled, or expired; Admin account pending, declined, or deactivated; Too many wrong OTP tries (the user waits 15 minutes)

### UC2: Searching  (Lucid sequence page 38)
The second use case lets users find crops that fit their plans. Farmers can search by name in English, Filipino, Cebuano, or local names, or filter crops by best planting season, crop type, and harvest time, with results sorted by harvest time. A saved offline library keeps searching available even without an internet connection.
- **Actor:** Farmer, Admin, Guest, System
- **Goal:** To find crops that suit the farmer's planting plans by searching by name or filtering by best planting season, crop type, and harvest time.
- **Preconditions:** (1) The crop database contains crop records. (2) The farmer is on the crop list page. (An account is not required.)
- **Trigger:** The farmer wants to look for a specific crop or browse crops that match certain criteria.
- **Scenarios:** Search Crops by Name; Search Crops by Filtering; The App Updates the Offline Crop Library
- **Exceptions:** Nothing found (no crop matches the searched name or the selected filters); No internet connection (the app uses the saved offline library and shows its last-updated date)

### UC3: Saved and Unsaved Crops  (Lucid sequence page 39)
The third use case lets farmers keep a personal list of crops they are interested in. Saving a crop lets them reopen its growing guide quickly without searching the database again, and saved crops can also be used in the AI Planning Assistant.
- **Actor:** Farmer, Admin
- **Goal:** To keep a personal list of crops or varieties the farmer is interested in, so they can open those crops' growing guides quickly (and use them in the AI Planning Assistant, Use Case 8) without searching the database every time.
- **Preconditions:** (1) The farmer is logged in (Use Case 1). (2) The farmer is viewing a crop's details page or the Saved Crops list.
- **Trigger:** The farmer finds a crop they want to keep track of, or no longer wants to keep track of, while browsing or viewing season recommendations.
- **Scenarios:** Farmer Taps "Save" on the Crop Details Page; Farmer Unsaves a Crop (taps "Saved" on the Crop Details Page or "Remove" in the Saved Crops list)
- **Exceptions:** The crop is already saved (the button shows "Saved", so it cannot be added twice); The crop is not saved (there is no unsave option); Not enough phone storage to keep the crop offline (the crop is still saved, without offline access)

### UC4: Track My Crops  (Lucid sequence page 40)
The fourth use case lets farmers track the crops they have actually planted. Once a farmer enters a planting date, SAKA computes the crop's estimated harvest date, so the farmer can plan their work without calculating it themselves. Finished crops are cleared automatically after a warning, keeping the list up to date.
- **Actor:** Farmer, Admin, System
- **Goal:** To keep a list of the crops the farmer has actually planted, so they can see each crop's estimated harvest date and plan their work without computing it themselves.
- **Preconditions:** (1) The farmer is logged in (Use Case 1). (2) The farmer is on a crop's details page (to add a crop) or on the "My Crops" page (to view, edit, or remove crops).
- **Trigger:** The farmer plants a crop and wants to track when it will be ready to harvest.
- **Scenarios:** Farmer Adds a Planted Crop to "My Crops"; Farmer Views "My Crops"; Farmer Removes a Crop from "My Crops"; The System Auto-Clears a Finished Crop; Farmer Edits a Planting Date
- **Exceptions:** Invalid planting date (empty or in the future); No crops in "My Crops"; The farmer does not respond to the auto-clear warning (the crop is removed 30 days after its estimated harvest date); Not enough phone storage to keep the crop offline (the crop is still added, without offline access)

### UC5: Harvest Notification  (Lucid sequence page 41)
The fifth use case is triggered by the system rather than a user. Using the estimated harvest dates from My Crops, SAKA reminds farmers three days before and on the day a crop is ready, so they can prepare for harvest. Reminders are sent by push notification, with an SMS copy for subscribers.
- **Actor:** System (sends the notification); Farmer or Admin with crops in "My Crops" (receives it)
- **Goal:** To remind users of the estimated harvest dates of the crops in "My Crops" by push notification, with an SMS copy for users subscribed to SMS harvest reminders.
- **Preconditions:** (1) The user has at least one crop in "My Crops." (2) The crop has a planting date, so the system can compute the estimated harvest date. (3) The user's harvest reminder notifications are turned on in Settings.
- **Trigger:** The estimated harvest date of a crop in "My Crops" is three days away or has arrived.
- **Scenarios:** The System Sends a Harvest Notification (Three Days Before the Harvest Date); The System Sends a Harvest Notification (On the Harvest Date)
- **Exceptions:** Harvest reminders are turned off (nothing is sent); SMS delivery fails: the system retries every 30 minutes, at most 3 tries, then tells the user by push notification and an in-app banner

### UC6: Admin Control  (Lucid sequence page 42)
The sixth use case gives admins control over the crop database. Since farmers rely on this data for planting and harvest decisions, admins must be able to add, update, hide, and delete crops, and every change is recorded in a change log that the Master Admin can review.
- **Actor:** Admin
- **Goal:** To keep the crop database accurate by adding, updating, hiding, and deleting crops, with each crop's name in English, Filipino, and Cebu-Bisaya. Every change is recorded in the change log (reviewed by the Master Admin in Use Case 14).
- **Preconditions:** (1) The admin's account is Active and the admin is logged in. (2) The admin is on the Crop Management page.
- **Trigger:** The admin opens the Crop Management page and chooses to add, update, hide, unhide, or delete a crop.
- **Scenarios:** Admin Adds a Crop; Admin Updates a Crop; Admin Deletes a Crop; Admin Hides or Unhides a Crop
- **Exceptions:** Required crop details are missing or invalid (adding or updating); One of the crop's names is already used by another crop (adding or updating); The crop is in a farmer's "My Crops" (deleting)

### UC7: Suggest a Crop  (Lucid sequence page 43)
The seventh use case lets farmers help grow the crop database. When a crop they plant is missing, farmers can suggest it, admins review the suggestion, and the farmer is told the outcome, including the reason if it was not added.
- **Actor:** Farmer, Admin
- **Goal:** To let farmers request crops that are missing from the database, and let admins review those requests and tell the farmers the outcome. Suggestions are stored in the "Suggested Crops" database.
- **Preconditions:** (1) The farmer is logged in (to submit and view suggestions). (2) The admin's account is Active and the admin is logged in (to review suggestions).
- **Trigger:** The farmer taps the "Suggest a Crop" button, which is always on the main screen and on the "My Suggestions" page; or the admin opens the list of suggested crops.
- **Scenarios:** The Farmer Submits a Crop Suggestion; The Admin Reviews a Crop Suggestion; The Farmer Views "My Suggestions"; The Farmer Acknowledges a Rejected Suggestion
- **Exceptions:** The crop name is empty; The crop already exists in the crop database; The same crop was already suggested by any farmer and is in the Suggested Crops database; There are no suggested crops yet (farmer's or admin's list)

### UC8: AI Planning Assistant  (Lucid sequence page 44)
The eighth use case gives farmers a simple planting plan for a chosen crop. Using the crop's data and the forecast for the farmer's location, the AI Planning Assistant explains when to plant, what to do along the way, and when to expect harvest, and it can create a new plan when the weather changes.
- **Actor:** Farmer, Admin, AI Service, System
- **Goal:** To give the farmer a simple, easy-to-follow planting plan for a chosen crop, based on the crop's data and the weather forecast for their farm location, so the farmer knows when to plant, what to do, and when to expect harvest.
- **Preconditions:** (1) The farmer is logged in. (2) The farmer is on a crop's details page or the AI Planner page. (3) The chosen crop exists in the crop database with its best planting season and days to harvest.
- **Trigger:** The farmer wants a simple planting plan for a crop, or wants to see or update a plan they already have.
- **Scenarios:** The Farmer Generates a Planting Plan for the Chosen Crop; The Farmer Views a Saved Plan; The Farmer Generates a New Plan Because the Weather Changed; The Farmer Picks a Different Crop and Generates a Plan for It
- **Exceptions:** The weather forecast is unavailable, so the system uses the last saved forecast and shows its date; The farmer has no saved plans yet; The plan could not be generated (AI service error or no internet connection), so the farmer is asked to try again

### UC9: Weather-Based Farming Recommendation  (Lucid sequence page 45)
The ninth use case is the core of SAKA's weather-based advice. Using fixed rules instead of AI, the weather rule engine compares the forecast with a crop's ideal conditions and tells the farmer whether it is Recommended, Moderately Recommended, or Not Recommended to plant a crop or harvest one from My Crops.
- **Actor:** Farmer, Admin, System
- **Goal:** To tell the farmer whether the weather is Recommended, Moderately Recommended, or Not Recommended for planting or harvesting a crop, using fixed rules, by showing the result on screen and sending it by push notification (and by SMS to subscribers).
- **Preconditions:** (1) The farmer is logged in; their farm location was set at sign-up (Use Case 1). (2) For a planting check, the crop has ideal weather values (ideal temperature range and maximum rainfall) in the database. (3) For a harvest check, the crop is in "My Crops" with a valid planting date.
- **Trigger:** The farmer taps "Check Planting" on a crop's details page, or "Check Harvest" on a crop card in "My Crops."
- **Scenarios:** Planting: The Rule Engine Recommends Planting; Planting: The Rule Engine Moderately Recommends Planting; Planting: The Rule Engine Does Not Recommend Planting; Harvest: The Rule Engine Recommends Harvesting Now; Harvest: The Rule Engine Moderately Recommends Harvesting Early; Harvest: The Rule Engine Does Not Recommend Harvesting Yet
- **Exceptions:** The weather forecast is unavailable, so the system uses the last saved forecast and shows its date; The crop has no ideal weather values (planting check unavailable); The crop is not in "My Crops" (the "Check Harvest" button is not shown)

### UC10: SMS Alerts Subscription  (Lucid sequence page 46)
The tenth use case lets users choose to receive important alerts by SMS for free. Since not every farmer is always online, SMS keeps them informed even on basic phones. Users can subscribe during sign-up or later in Settings, choose which alert types to receive, and unsubscribe anytime, including by replying STOP.
- **Actor:** Farmer, Admin
- **Goal:** To let users choose, for free, to also receive important alerts by SMS: at the end of sign-up or later in Settings, choosing which alert types to receive and unsubscribing anytime. Everyone already receives push notifications; SMS is an optional extra.
- **Preconditions:** (1) The user has an account (or is finishing sign-up, Use Case 1). (2) The user's location was set at sign-up. (3) For Settings: the user is logged in.
- **Trigger:** The user ticks "Send me SMS alerts" at the end of sign-up, or opens Settings to subscribe, change SMS alert types, or unsubscribe; or the receiving phone replies STOP to an SMS alert.
- **Scenarios:** The User Subscribes During Sign-Up; The User Subscribes in Settings; The User Chooses SMS Alert Types; The User Unsubscribes from SMS Alerts; The Receiving Phone Replies STOP
- **Exceptions:** The mobile number format is invalid (Settings); The verification code is wrong or expired (Settings); The number is already subscribed; The receiving phone replies STOP (the number is unsubscribed)

### UC11: Seasonal Planting Notification  (Lucid sequence page 47)
The eleventh use case tells users when a crop's planting season begins. Instead of simply announcing the season, SAKA checks the forecast first, so farmers are told to plant, plant with care, or wait, depending on whether the coming weather is clear, uncertain, or stormy.
- **Actor:** System (sends the alerts); Users in the location (receive them)
- **Goal:** To tell users when a crop's planting season starts, with advice that matches the weather forecast for their location, so farmers are not told to plant during bad weather. Sent by push to everyone with planting season updates turned on, and by SMS to subscribers who chose this type.
- **Preconditions:** (1) A crop in the database has a planting season start month that begins today (the 1st day of that month). (2) Storm thresholds are set in the rule engine. (3) Users have a location in their account.
- **Trigger:** The scheduled daily check finds a crop whose planting season starts today.
- **Scenarios:** The System Sends a "Good Time to Plant" Alert (Clear forecast); The System Sends a "Plant with Care" Alert (Caution forecast); The System Sends a "Wait Before Planting" Alert (Storm forecast)
- **Exceptions:** No crop's planting season starts today, so nothing is sent; No users in a location have planting season updates turned on; SMS delivery fails: the system retries every 30 minutes, at most 3 tries, then tells the user by push notification and an in-app banner; The forecast is unavailable, so the system uses the last saved forecast

### UC12: Weather Recommendation Alert  (Lucid sequence page 48)
The twelfth use case warns users when a storm is forecast for their location, based on SAKA's own weather thresholds. Farmers with planted crops receive advice for each crop, either to harvest early if it is nearly mature or to protect it, while users without planted crops are told that it is not a good time to plant. An all-clear is sent once the weather improves.
- **Actor:** System (sends the alerts); Users in the location (receive them)
- **Goal:** To warn users when a storm or rainstorm is forecast for their location, so farmers can protect their crops or harvest early based on how close each crop in "My Crops" is to harvest, and everyone else knows it is not a good time to plant. Sent by push to everyone with weather alerts turned on, and by SMS to subscribers who chose this type.
- **Preconditions:** (1) Users have a location in their account and weather alerts turned on. (2) Storm thresholds are set in the rule engine. (3) For users with planted crops, each crop in "My Crops" has a planting date, so the system can compute how much of its harvest time has passed.
- **Trigger:** The scheduled weather check (every 3 hours, or every hour while a storm alert is active) finds a forecast for a location that reaches the storm thresholds (wind of 62 km/h or more, or rain of 15 mm/h or more for 2 hours); or finds that a location under a storm alert has returned to Clear (wind below 39 km/h and rain below 7.5 mm/h).
- **Scenarios:** The System Sends a Storm Alert to Users with Planted Crops ("harvest early" or "protect your crop" per crop); The System Sends a Storm Advisory to Users without Planted Crops; The System Sends an All-Clear When the Weather Improves
- **Exceptions:** No storm is forecast, or the location was already alerted at the same level, so nothing new is sent; No users in the location have weather alerts turned on; SMS delivery fails: the system retries every 30 minutes, at most 3 tries, then tells the user by push notification and an in-app banner; The forecast is unavailable, so the system uses the last saved forecast

### UC13: Settings  (Lucid sequence page 49)
The thirteenth use case lets users adjust the app to their needs on one simple screen. From Settings, users can manage their notifications, SMS alerts, location, offline library, language, text size, and account, while guests can change only the language, text size, and help pages.
- **Actor:** Guest (limited), Farmer, Admin
- **Goal:** To let users adjust the app to their needs on one simple screen with large buttons and toggles: notifications, SMS alerts, location, offline library, language, text size, and their account.
- **Preconditions:** (1) The user opened Settings. (2) Guests (not logged in) see only Language, Text Size, and Terms, Privacy Policy, and Help; all other settings need an account.
- **Trigger:** The user wants to change how the app notifies them, where they are, how the app looks, or their account.
- **Scenarios:** The User Turns Push Notifications On or Off; The User Changes Their Location; The User Changes the Language; The User Changes the Text Size; The User Manages Their Account; The User Views the Terms, Privacy Policy, and Help; The User Manages the Offline Library
- **Exceptions:** The new phone number is invalid or already has an account; The OTP for the new number is invalid or expired; The user cancels logging out or deleting the account; Not enough phone storage to add a crop to the offline library, or no internet to download it

### UC14: Master Admin Dashboard  (Lucid sequence page 50)
The fourteenth use case gives the SAKA team control over who can manage crop data. Through the Master Admin Dashboard, team members invite and verify admins, deactivate admins who no longer need access, cancel unused invite links, and trace and undo changes made to crops.
- **Actor:** Master Admin (one account per SAKA team member)
- **Goal:** To control who can manage the crop database and keep it trustworthy: invite and verify admins, deactivate admins who no longer need access, cancel unused invite links, and trace and undo changes to crops.
- **Preconditions:** (1) The Master Admin is logged in to the Master Admin Dashboard (phone number and OTP, Use Case 1); each SAKA team member has their own Master Admin account, set up in advance. (2) For invites: the Master Admin has already confirmed the invitee's name, office or organization, and position through the team's contacts.
- **Trigger:** The Master Admin wants to add an admin, a new admin account is waiting for verification, an admin no longer needs access, an invite link should be withdrawn, or a crop change needs to be checked or reversed.
- **Scenarios:** Master Admin Sends an Admin Invite Link; Master Admin Verifies an Admin Account; Master Admin Views the Change Log and Undoes a Change; Master Admin Deactivates an Admin Account; Master Admin Cancels an Unused Invite Link
- **Exceptions:** No pending admin accounts; The added crop to be undone is in a farmer's "My Crops"; The invite link was already used, so it cannot be cancelled; The Master Admin cancels a confirmation; The invite link expired (the Master Admin sends a new one)

### UC15: Quick Tour  (Lucid sequence page 51)
The fifteenth use case introduces first-time users to the app. A short step-by-step tour, different for guests, farmers, and admins, points out the main parts of the app each user can access, and it can be skipped or replayed later from Settings.
- **Actor:** Guest (not signed up), Farmer, Admin, System
- **Goal:** To show first-time users around the parts of the app they can use, step by step, so they can start using SAKA without help. The tour differs by role.
- **Preconditions:** (1) Guest tour: the user chose a language and tapped "Continue as Guest" (Use Case 1, Scenario 4). (2) Farmer tour: the farmer just finished their first sign-up. (3) Admin tour: the admin logs in for the first time after the Master Admin approved their account (Use Case 14). (4) Replay: any user, from Settings > Help (guests replay the guest tour).
- **Trigger:** A user reaches the app for the first time in their role, or taps "Replay Quick Tour" in Settings > Help.
- **Scenarios:** Guest Takes the Quick Tour; Farmer Takes the Quick Tour; Admin Takes the Quick Tour; User Replays the Quick Tour
- **Exceptions:** The user taps "Skip" (the tour ends and is marked as seen); The tour for that role was already seen (it does not start automatically again)

### UC16: Crop Usage Statistics  (Lucid sequence page 52)
The sixteenth use case helps admins and the SAKA team understand how farmers use the app. It records how often crops are viewed, saved, planted, and checked, along with searches that found nothing, and shows only totals so that no individual farmer can be identified.
- **Actor:** Admin, Master Admin (SAKA team), System
- **Goal:** To show how farmers use each crop in SAKA (views, Saved Crops, My Crops, harvests, weather checks, planting plans) and what they search for but cannot find, so admins and the SAKA team can decide which crops to add or improve. Only totals are shown, never individual users.
- **Preconditions:** (1) The admin's account is Active, or the user is the Master Admin, and they are logged in. (2) Usage data has been recorded.
- **Trigger:** The admin or Master Admin opens the Statistics page.
- **Scenarios:** The System Records Usage Data; Admin Views Crop Usage Statistics; Master Admin Views Usage Statistics
- **Exceptions:** No usage data yet for the chosen period (the system displays "No data for this period yet"); A location has fewer than 5 users for a count (shown as "fewer than 5" to protect privacy)

### UC17: Crop Calendar  (Lucid sequence page 53)
The seventeenth use case brings each farmer's important dates together on one calendar. It shows the planting dates, early-harvest windows, and estimated harvest dates of crops in My Crops, the planting season starts of Saved Crops, and the seasons for the farmer's location, which are based on the usual season months built into the app.
- **Actor:** Farmer, Admin (using farmer features), System
- **Goal:** To show on one calendar the planting dates, early-harvest windows, and estimated harvest dates of every crop in the user's My Crops, the planting season starts of their Saved Crops, and the seasons for their location (rainy, dry, and cool), so farmers who grow many different crops can plan and monitor their work in one place.
- **Preconditions:** (1) The user is logged in as a farmer or an admin. (2) The user's location is set (farm location for farmers, own location for admins).
- **Trigger:** The user taps "Calendar" in the main menu.
- **Scenarios:** The Farmer Views the Crop Calendar; The Farmer Filters the Calendar; The Farmer Views the Upcoming List; The System Updates the Season Periods
- **Exceptions:** No crops in My Crops or Saved Crops yet (the calendar shows only the seasons and "Add crops to My Crops to see their planting and harvest dates here"); No internet connection (the calendar uses the crop dates kept on the phone (Use Case 2) and the last saved seasons, and shows their last-updated date); The season's start month has not been reached yet (the calendar shows its usual months, labelled "Expected")

## 9. Screens (wireframes in `docs/wireframes/`, Figma: https://www.figma.com/design/eRtNquaSlZtnfnoUQofHhx)

| File | Screen | What it shows |
|---|---|---|
| `wf_00.png` | Launch Screen | This is the first screen users see when they open the app. It shows the SAKA logo and the tagline "Plant smart. Harvest on time." After a brief delay, the screen moves to the log in page. |
| `wf_01.png` | Farmer Logs In | Users choose their language, English or Cebuano, and enter their mobile number. Pressing "Send code" sends a one-time code by SMS and directs them to the verification screen. New users can switch to the Sign Up tab, and users can also continue as guests. |
| `wf_01b.png` | Farmer Signs Up | New farmers enter their mobile number and farm location, opt in to free SMS alerts if they want, and agree to the Terms of Service and Privacy Policy. Pressing "Create account" sends a code to verify their number. |
| `wf_15.png` | Farmer Verifies Mobile Number | Users enter the six-digit code sent to their number, and a timer shows when they can ask for a new code. A correct code logs them in, while "Change number" brings them back to the log in page. |
| `wf_16.png` | Too Many Wrong Codes | This screen appears after five wrong codes. Code entry is paused for 15 minutes, and a countdown shows when the user can try again. |
| `wf_20.png` | Admin Signs Up from Invite Link | Admins sign up through an invite link sent by the Master Admin. They enter their full name, position, office, and mobile number, and their account stays pending until the Master Admin verifies it. |
| `wf_21.png` | Invite Link Expired | This screen appears when an admin opens an invite link older than seven days and tells them to ask the Master Admin for a new one. |
| `wf_02.png` | Homepage Screen | The homepage shows the weather for the farmer's location, a four-day forecast, any storm alert, a short list of their crops with days left to harvest, and crops in season this month. |
| `wf_10.png` | First-Time Quick Tour | On their first log in, farmers see a short five-step tour over the homepage, highlighting one part of the screen at a time. Users can press "Next" to continue or "Skip" to close the tour. |
| `wf_03.png` | Farmer Searches and Filters Crops | Farmers search for crops by name and filter them by best season, crop type, and harvest time. Results are sorted by harvest time, and the Saved tab lists bookmarked crops. |
| `wf_04.png` | Farmer Views Crop Details and Planting Check | This screen shows a crop's names, best season, days to harvest, ideal temperature, and how to grow it. The Planting Check gives a weather-based recommendation using the forecast for the next seven days. |
| `wf_17.png` | Farmer Adds Planting Date | Farmers pick the date they planted the crop, and the screen shows the estimated harvest range and the reminder schedule before the crop is added to My Crops. |
| `wf_05.png` | Farmer Views My Crops | This screen lists the farmer's planted crops with their growth progress and estimated harvest dates, with buttons to check the harvest, edit the date, or remove the crop. |
| `wf_05a.png` | Remove Crop Modal | This modal asks the farmer to confirm before removing a crop from My Crops, since they will stop getting its harvest reminders. |
| `wf_18.png` | Farmer Checks Harvest | This screen shows how close a crop is to harvest. If a storm is expected, a warning suggests harvesting early, and the farmer can mark the crop as harvested. |
| `wf_07.png` | Farmer Views Alerts | This screen lists notifications that can be filtered by weather, harvest, or season, including a notice when an SMS alert fails after three tries. |
| `wf_06.png` | Farmer Views Planting Plan | This screen shows a suggested planting plan for a selected crop, with a short summary and a timeline of steps from soil preparation to harvest. |
| `wf_08.png` | Farmer Suggests a Crop | Farmers suggest a crop that is not in the app and track their past suggestions as Under review, Approved, or Not added with the admin's reason. |
| `wf_08a.png` | Suggestion Sent Pop-Up | This pop-up confirms that the suggestion was sent and will be reviewed by an admin. |
| `wf_09.png` | Farmer Manages Settings and SMS Alerts | Farmers turn notifications on or off, manage SMS alerts, and change their farm location, language, and text size. |
| `wf_11.png` | Admin Views Crop Database | This screen lists every crop in the database, filtered by all, visible, or hidden, with options to edit, hide, or delete each crop. |
| `wf_19.png` | Admin Adds or Edits a Crop | Admins enter or update a crop's names, type, best season, days to harvest, ideal temperature, and growing guide, and choose whether farmers can see it. |
| `wf_11a.png` | Delete Crop Modal | This modal asks the admin to confirm before deleting a crop, since farmers will no longer see it. |
| `wf_12.png` | Admin Reviews Crop Requests | This screen lists crops suggested by farmers. Admins can approve and add a crop or reject it with a reason that is sent back to the farmer. |
| `wf_13.png` | Admin Views Statistics | This screen shows app usage over a chosen period, the most planted crops, and crops farmers searched for but could not find, with small counts shown as "fewer than 5". |
| `wf_14.png` | Master Admin Verifies Admins and Reviews Changes | The Master Admin sends invite links, verifies or declines admins, and reviews a change log where any change can be undone. |
| `wf_14a.png` | Decline Admin Modal | This modal asks the Master Admin to confirm before declining an admin. |

Lab 12 components (one Lucid page each, pages 83–110) and what they must do:

- **User Account Management Subsystem: Authentication Function** — Handles sign-up, log in, and admin sign-up through invite links using a phone number and OTP, and works with the OTP and Verification Service to send and check codes.
- **User Account Management Subsystem: Settings Function** — Lets users manage notifications, location, language, text size, the offline library, and their account.
- **User Account Management Subsystem: Admin Account Administration Function** — Supports the Master Admin in sending invite links, verifying, declining, and deactivating admin accounts.
- **User Account Management Subsystem: Quick Tour Function** — Runs the step-by-step tour for guests, farmers, and admins, and lets users skip or replay it.
- **Crop Information Management Subsystem: Crop Search and Filter Function** — Searches crops by name and filters them by season, crop type, and harvest time, using the offline library when there is no internet.
- **Crop Information Management Subsystem: Crop Database Management Function** — Lets admins add, update, hide, unhide, and delete crops, recording every change in the change log.
- **Crop Information Management Subsystem: Crop Suggestions Function** — Receives crop suggestions from farmers, checks for duplicates, and lets admins approve or reject them with a reason.
- **Crop Tracking and Calendar Subsystem: Saved Crops Function** — Saves and unsaves crops and sets whether each saved crop is available offline.
- **Crop Tracking and Calendar Subsystem: My Crops Tracking Function** — Stores planted crops, computes estimated harvest dates and early-harvest windows, and auto-clears finished crops.
- **Crop Tracking and Calendar Subsystem: Crop Calendar Function** — Shows planting dates, harvest windows, season starts, and season bands on a monthly calendar and an upcoming list.
- **Usage Statistics Subsystem: Usage Recording Function** — Records crop views, saves, plantings, weather checks, and searches that found nothing.
- **Usage Statistics Subsystem: Statistics and Reports Function** — Totals usage data by period and location, hides counts below five, and exports reports.
- **Alerts and Notifications Subsystem: Harvest Notifications Function** — Schedules and sends harvest reminders three days before and on each estimated harvest date.
- **Alerts and Notifications Subsystem: SMS Alerts Subscription Function** — Manages SMS subscriptions, number verification, alert types, and unsubscribing.
- **Alerts and Notifications Subsystem: Seasonal Planting Alerts Function** — Finds crops whose planting season starts and sends advice that matches the forecast.
- **Alerts and Notifications Subsystem: Storm Alerts Function** — Checks locations against the storm thresholds and sends storm alerts, advisories, and all-clear messages.
- **Weather-Based Planning Subsystem: AI Planning Assistant Function** — Requests a planting plan for a chosen crop from the AI service and saves the plans for the farmer.
- **Weather-Based Planning Subsystem: Weather-Based Recommendation Function** — Runs planting and harvest checks and shows whether the weather is Recommended, Moderately Recommended, or Not Recommended.
- **Infrastructure Services: OTP and Verification Service** — Generates and checks one-time passwords, enforcing the 60-second resend wait and the 15-minute lock after five wrong tries.
- **Infrastructure Services: Offline Library Sync Service** — Keeps the crops saved on the phone up to date and clears them on log out.
- **Infrastructure Services: Report Service (PDF and CSV)** — Exports usage statistics as PDF and CSV reports.
- **Infrastructure Services: Scheduler** — Runs timed checks, including storm checks every three hours (hourly during a storm), daily reminders at 6 AM, and the daily season check.
- **Infrastructure Services: Push Notification Service** — Delivers push notifications and in-app banners to users' phones.
- **Infrastructure Services: SMS Service** — Sends SMS messages through the SMS gateway and retries failed messages every 30 minutes, up to three tries.
- **Infrastructure Services: Weather Rule Engine** — Applies SAKA's fixed weather thresholds to return Storm, Caution, or Clear levels and crop-specific advice.
- **Infrastructure Services: AI Planning Connector** — Connects SAKA to the external AI service used to generate planting plans.
- **Infrastructure Services: Weather Data Service** — Retrieves forecasts from Open-Meteo and falls back to the last saved forecast when it is unavailable.
- **Infrastructure Services: Season Check Service** — Checks once a day whether each season has started or ended, based on the usual season months built into the app.

## 10. Gaps and decisions to confirm with the team

- **Crop Calendar (UC17) has no wireframe.** Design it from section 5 (month view, legend, season bands, filters, Upcoming list) and the Lab 12 Crop Calendar page (Lucid page 92). Reach it from the farmer dashboard ("Calendar").
- **Harvest Notification (UC5)** has no dedicated screen: it shows as push notifications and entries in the Alerts screen.
- Guest home, Offline Library settings, Admin/Master Admin Statistics report download, Help/Terms pages, and Change Log undo dialog are described in the labs but not fully drawn: build them in the same style as the wireframes.
- Values still not decided: real `max_rainfall` values (placeholders now), Rice's ideal minimum temperature, and a check of the new crops' Filipino/Cebuano names. Caution thresholds and Cebu season months are decided (see section 5). Put them in a `config` table / settings file and **ask the team**; do not guess silently.
- ~~AI provider~~: decided 7 Dec 2026, Qwen (OpenRouter) first, Gemma (Google AI Studio) as backup.
- The old Figma draft shows a "four-day forecast" on the homepage; the rule engine uses a **7-day** forecast. Show what the wireframe shows, but compute with 7 days.

## 11. Build order (team decision, 5 Dec 2026: MVP first)

Done: Supabase schema + grants + seed (thresholds, Cebu seasons, 10 locations); FastAPI skeleton with `access.py` and `/health`.

**MVP: one complete loop.** A farmer signs up, finds a crop, checks the weather, plants it, tracks it, and gets reminded at harvest; an admin keeps the crop list up to date.

1. ~~Expo app skeleton~~ (done 5 Dec 2026).
2. ~~UC1 Authentication: farmer sign-up and log in with OTP only~~ (code done 5 Dec 2026: `backend/business/auth.py`, `services/otp.py`, `app/src/app/guest/login.tsx`, `verify.tsx`; the developer preview was removed; tested on a phone 5 Dec 2026 with a Supabase test phone number: sign-up, log in, log out, lock after 5 wrong codes). Invite-link admin sign-up came with UC14, the farmer Quick Tour with UC15, clearing offline data on log out with UC2/UC3.
3. ~~UC2 Searching (search, filters, crop details)~~ (code done 5 Dec 2026: `app/src/lib/cropSearch.ts`, `cropLibrary.ts`, `components/CropSearch.tsx`, `CropDetails.tsx`, routes `farmer/crops/` and `guest/crop/[id]`; anonymous usage events via `backend/business/usage.py`). Look follows the old Figma draft (sage background, white cards, green). Offline library: a copy of visible crops in localStorage with **delta sync** (done 8 Dec 2026, tested on a phone: only crops changed since the newest `last_updated` or missing on the phone are downloaded; hidden/deleted crops are dropped); per-crop offline toggles came with UC13. Harvest time group edges (≤7, ≤14, ≤21, ≤30, >30 days) need team confirmation.
4. ~~UC3 Saved and Unsaved Crops~~ (code done 5 Dec 2026: `app/src/state/savedCrops.tsx`, `components/SaveButton.tsx`, `SavedCropsList.tsx`, `AccountPrompt.tsx`; saved list kept on the phone in `lib/savedCropsCopy.ts`; guests who tap Save return to the crop after log in via `lib/returnAfterLogin.ts`; usage event `save`). "Not enough storage" check done 9 Dec 2026 (`lib/offlineChoice.ts`: under 10 MB free, the crop is saved / added without offline access and the farmer is told; same for the Offline Library switches) and changing a saved crop's offline toggle later (Offline Library settings, UC13).
5. ~~UC4 Track My Crops~~ (code done 5 Dec 2026: `backend/business/my_crops.py` with `data/my_crops.py`, tests in `tests/test_my_crops.py`; app `state/myCrops.tsx`, `lib/myCropStage.ts`, `components/PlantingDateForm.tsx`, `MyCropCard.tsx`, `AutoClearNotice.tsx`, routes `farmer/crops/plant/[id]` and `farmer/my-crops/`; tested live against Supabase as the test farmer). The app reads its own entries from Supabase; every change goes through the backend. The 6:00 AM "Did you harvest...?" warning and the daily auto-clear run came with UC5 (Scheduler).
6. ~~UC9 Weather-Based Farming Recommendation~~ (code done 5 Dec 2026: `backend/services/weather_rules.py` (rule engine), `services/weather_data.py` (Open-Meteo, saved in `weather_forecasts`, reused for 3 hours, last saved forecast if Open-Meteo fails), `business/weather_recommendation.py` (`/weather/planting-check`, `/weather/harvest-check`, recorded in `weather_checks` + usage event), tests `test_weather_rules.py`, `test_weather_recommendation.py`; app `components/PlantingCheckCard.tsx` on crop details, `farmer/my-crops/harvest/[entryId].tsx`; tested live). **Team decisions 5 Dec 2026:** planting check rule "strict": Storm in the next 7 days → Not Recommended; Caution, or any day outside the ideal values → Moderately Recommended; Clear and every day ideal → Recommended (a day is ideal when its average temperature is within the crop's range and its total rain ≤ max_rainfall). Heavy rain counts only when it lasts the set hours in a row. The harvest check looks for a storm in the next 3 days (same as storm alerts); `planting_window_days` = 7, `harvest_window_days` = 3 in `app_config`. Not done yet: the push copy of the result (with the Push Notification Service, UC5) and the SMS copy (UC10).
   Farmer home screen (wf_02) done 6 Dec 2026: `app/src/app/farmer/home.tsx`, `components/HomeWeatherCard.tsx`, backend `GET /weather/home` (now, next 4 days, storm level for the next 3 days, 7-day level for the "In season this month" advice). Left out until their features exist: notification bell (Alerts), "Suggest a crop" (UC7), farmer name (not collected at sign-up), weather words/pictures (added 9 Dec 2026: "Partly cloudy" etc. from Open-Meteo `weather_code`, `docs/changes-from-labs.md` C37; run migration `20261209010000_weather_codes.sql`).
7. ~~UC5 Harvest Notification~~ (code done 6 Dec 2026: `backend/services/scheduler.py` (APScheduler, 6:00 AM Asia/Manila, started with the backend), `business/daily_jobs.py` (reminders, auto-clear warning, auto-clear; run by hand with `.venv/bin/python run_daily_jobs.py [YYYY-MM-DD]`), `business/harvest_notifications.py` (two reminders per entry in `harvest_reminders`, scheduled on add/edit; one combined message per user), `business/notifications.py` (`notify()`: settings check → `notifications` row → push; push-token routes), `services/push.py` (Expo push service); app `lib/pushNotifications.ts`, Alerts screen `farmer/home/alerts.tsx` (wf_07, opened from Home); tests `test_harvest_notifications.py`; daily run tested live). **Team decisions 6 Dec 2026:** Expo Go on Android cannot receive push (Expo SDK 53+), so for now notifications are saved and shown in Alerts; real push starts after the team makes a development build (Expo/EAS project, `extra.eas.projectId`, Firebase FCM credentials). New table `push_tokens` (migration `20261206000000_push_tokens.sql`, not in the Lab 12 ERD: users 1–many push_tokens). Not done yet: "Harvested" / "Keep Tracking" buttons inside the push itself (needs the development build; they are on the My Crops screen). SMS copies came with UC10, harvest date changes with UC6.
8. ~~UC6 Admin Control, basic add and edit~~ (code done 6 Dec 2026: `backend/business/crops.py` (`POST /crops`, `PATCH /crops/{id}`; checks name every wrong field; "Crop already exists."; `change_log` rows for add / edit (changed fields only) / hide / unhide; other Active admins notified; "New Crop Alert!" to farmers for a new visible crop; new days_to_harvest moves My Crops dates and reminders and tells the owners; two admins editing → 409 `changed_by_other` with the latest version), tests `test_crops_admin.py`; app `admin/crop-database/index.tsx` (wf_11) and `[cropId].tsx` (wf_19, "new" = add); tested live). One days_to_harvest field (labs), not the wireframe's min/max. Test admin account `+639171234568` ("Test Admin", Active, made with the secret key: MVP shortcut) with a "Test log in (admin)" button (`EXPO_PUBLIC_DEV_TEST_ADMIN_PHONE`; the number must be a Supabase test number too). **Delete** done 8 Dec 2026 (`DELETE /crops/{id}`: refused with 409 `in_my_crops` while in any My Crops; the database removes Saved Crops and AI plans; change log keeps the whole crop for Undo; "Delete" on each Crop Database row and next to Save on the Edit screen + wf_11a pop-up, `app/src/lib/cropDelete.ts`, `docs/changes-from-labs.md` C30). Photo upload done 9 Dec 2026 (`PUT`/`DELETE /crops/{id}/photo`: JPG/PNG up to 2 MB, photo_source required, stored in the `crop-photos` bucket under a new name each time so Undo can bring the old one back; `data/crop_photos.py`; app picks the picture with `expo-image-picker` (installed with approval) on the Edit Crop screen). "In N My Crops" counts and Hide / Unhide on the list done 9 Dec 2026 (`GET /crops/in-my-crops`, `POST /crops/{id}/visibility`). Admins using farmer features: done 9 Dec 2026 ("Farmer view", `docs/changes-from-labs.md` C36).

Cebuano (6 Dec 2026): `app/src/i18n/en.json` and `ceb.json` are the team's translation files (350 keys, unchanged) plus 204 keys the built screens needed (written by Claude, marked in the review sheet). Screens use the team's key names (e.g. `nav.myCrops`, `crop.checkPlanting`); values from the database/backend map to keys in `app/src/i18n/keys.ts`. Notes: `docs/translations/I18N_NOTES.md`; native-speaker review sheet: `docs/translations/cebuano_review.csv`. Backend-made alerts follow the user's language since 9 Dec 2026: English in the code, Cebuano in `backend/i18n/push.ceb.json` (`services/push_texts.py`, `notify(..., ceb=(title, message))`; native-speaker check needed). Backend error messages stay English; the app shows its own text for each error code. Add every new key to both files.

MVP shortcuts: seed crops and the Master Admin (and MVP admin accounts) with SQL instead of building those screens; English first, Cebuano (`ceb.json`) once screens are stable; push notifications only, SMS mocked.

9. ~~UC12 Weather Recommendation Alert and UC11 Seasonal Planting Notification~~ (code done 6 Dec 2026: `backend/business/storm_alerts.py` (hourly job; a location is checked every 3 hours, every hour while its storm alert is active; Clear -> Storm sends per-crop advice to users with My Crops and an advisory to the rest; Storm -> Clear when the next 3 days are below `clear_wind`/`clear_rain` sends an all-clear; `locations.storm_alert_level` holds the state; run by hand with `.venv/bin/python run_storm_check.py`), `business/season_alerts.py` (6:00 AM daily run, on the 1st only; visible crops whose `planting_season_start` is this month; 7-day level -> good time / plant with care / wait; one alert per user; one `season_alerts` row per location and day), `services/weather_rules.is_all_clear`; tests `test_storm_alerts.py`, `test_season_alerts.py`; Alerts screen type names added in en/ceb; season alert tested live for 1 Dec 2026). SMS copies came with UC10.

10. ~~UC17 Crop Calendar~~ (code done 6 Dec 2026: backend `services/season_check.py` (Season Check Service: `season_periods` for last, this and next year from `season_months`, in the 6:00 AM run) + `data/season_periods.py`, tests `test_season_check.py`; app `lib/cropCalendar.ts` (events from the My Crops / Saved Crops copies on the phone, filters, Upcoming list), `lib/seasonPeriods.ts` (seasons for the user's province, copy on the phone, cleared on log out), `components/CropCalendarMonth.tsx`, `CalendarMarker.tsx`, screen `farmer/home/calendar.tsx`, "Calendar" button on Home). Design choices in `docs/changes-from-labs.md` C13–C15 (no wireframe; `calendar_events` table not filled). Admins use the calendar through "Farmer view" (C36).

11. ~~UC13 Settings~~ (code done 6 Dec 2026: backend `business/settings.py` (`/settings/location`, `/preferences`, `/notifications`, `/offline/...`, `/profile` (admins, Master Admins notified), `DELETE /settings/account`), `data/saved_crops.py`, tests `test_settings_api.py`; app `components/SettingsMenu.tsx`, `SettingsRows.tsx`, `components/settings/` (Location, OfflineLibrary, Account, Profile), routes `farmer/settings/`, `admin/settings/`, `guest/settings.tsx`, `info/[page].tsx`; `lib/phoneStorage.ts` (uses `expo-file-system`, installed with approval)). Team decisions 6 Dec 2026: SMS Alerts row "coming later" until UC10; Change phone number done 9 Dec 2026 (`POST /settings/phone/send-code`, `/verify`: code to the new number, same limits, SMS moves only if it went to the old account number; app `components/settings/ChangePhoneSettings.tsx`, shared `components/CodeEntry.tsx`; needs SMS_MODE cloud or local); Terms / Privacy / Help are placeholder pages until the team writes them. Details in `docs/changes-from-labs.md` C17–C19.

12. ~~UC8 AI Planning Assistant~~ (code done 7 Dec 2026: `backend/services/ai_planning_connector.py` (AI Planning Connector: Qwen first, Gemma backup, checks the answer), `business/ai_planning.py` (`POST /plans` generate or replace, `GET /plans`, `GET /plans/{id}`; 7-day forecast, last saved one if Open-Meteo fails; expected harvest = planting date + days_to_harvest; usage event "planting plan"), `data/planting_plans.py`, tests `test_ai_planning.py` (AI faked); app `lib/plans.ts`, Planner tab `farmer/planner/` (list, and `plan.tsx` = wf_06), `components/PlanButton.tsx` ("Generate Planting Plan" on crop details)). Details in `docs/changes-from-labs.md` C20. Not tested live yet: needs the two free keys in `backend/.env`.

13. ~~UC10 SMS Alerts, simple version~~ (code done 8 Dec 2026: `backend/services/sms.py` (SMS Service: `send_sms`, `check_sms_status`, `send_many`, `retry_due`, `gateway_health`; mock / local / cloud; quick retries on network errors and 5xx, 30-minute retries up to 3 tries; 160 characters with the STOP line), `services/sms_texts.py` + `backend/i18n/sms.en.json`, `sms.ceb.json` (SMS texts; the team's `sms.*` wording), `business/sms_alerts.py` (subscribe / unsubscribe routes `/sms/...`, the SMS copies of storm alerts, advisories, all-clears, season alerts, harvest reminders, harvest date changes, auto-clear warnings and check results, the 5-minute SMS job, admin tools `/admin/sms/test`, `/admin/sms/status/{id}`, `/admin/sms/health`), `data/sms_messages.py`, migration `20261208000000_sms_gateway.sql` (new columns on D20/D21: run it in the SQL Editor), tests `test_sms.py` (httpx faked; `tests/conftest.py` keeps every test in mock mode); app `components/settings/SmsSettings.tsx` (Settings > SMS Alerts), `admin/settings/sms-test.tsx` (Test SMS), SMS-failure banner on Alerts). Team decisions 8 Dec 2026 in `docs/changes-from-labs.md` A16–A17, B8–B11, C21–C22, D12–D14. Added 9 Dec 2026 (C38): another number with a code (`/sms/other-number/send-code`, `/verify`, same limits), choosing SMS types (`PATCH /sms/types`, none = unsubscribe after a confirm), the STOP reply (`POST /sms/incoming`, SMSGate `sms:received` webhook with `SMS_WEBHOOK_TOKEN`; works once the backend has a public HTTPS address and the webhook is registered); tests `test_sms_subscription.py`.

14. ~~Demo mode for the showcase~~ (code done 8 Dec 2026, only when `DEMO_MODE=true` in `backend/.env`: `backend/business/demo.py` (`/demo/status`, `/demo/weather`, `/demo/season`, `/demo/reset`, admins only, 404 when off), simulated forecasts in `services/weather_data.py` (memory only), `storm_alerts.apply_rules` and `season_alerts.send_for_location` with `demo_user_ids`; "[DEMO]" push + SMS only to test users (`sms_subscriptions.is_test`, migration `20261208010000_demo_test_subscribers.sql`); tests `test_demo.py`; app `admin/settings/demo.tsx`). Details in `docs/changes-from-labs.md` A18, B12, C23, D16.

15. ~~UC7 Suggest a Crop~~ (code done 8 Dec 2026: backend `business/suggestions.py` (`POST /suggestions`, `GET /suggestions/requests`, `POST /suggestions/reject`, `POST /suggestions/{id}/acknowledge`), `data/crop_suggestions.py`, "Approve and add" through `POST /crops` with `suggestion_ids` in `business/crops.py`, tests `test_suggestions.py`; app `farmer/home/suggest.tsx` (wf_08, wf_08a; "+ Suggest a Crop" on Home), `admin/requests/` (wf_12, new Requests tab; `add.tsx` reuses the Add Crop form), `components/RejectedSuggestionPopup.tsx` (in `farmer/_layout.tsx`), `lib/suggestions.ts`, `lib/cropRequests.ts`). **Team decisions 8 Dec 2026:** several farmers may suggest the same crop, shown to admins as one request "Suggested by N farmers" (wf_12, not the lab rule); a request is approved only when the admin saves the crop. Details in `docs/changes-from-labs.md` C25-C26. Not done yet: admins suggesting crops from the admin app (admins using farmer features), not tested on a phone yet.

16. ~~UC16 Crop Usage Statistics~~ (code done 8 Dec 2026, following the labs (Figures 16.2.1-16.2.3, 31, 83, 84, 100): backend `business/statistics.py` (daily totals in the 6:00 AM run -> `usage_statistics` per period and place; `GET /statistics`, `GET /statistics/crops/{id}`, `POST /statistics/report` -> one-time link `GET /statistics/report/{token}`), `services/reports.py` (Report Service, PDF with `reportlab` (installed, in requirements.txt) and CSV), `data/usage_statistics.py`, tests `test_statistics.py`; app `components/StatisticsView.tsx`, `CropStatisticsView.tsx`, `lib/statistics.ts`, admin Stats tab `admin/stats/`, Master Admin tabs `master-admin/` (Statistics, Settings; `session.homeFor`)). Details in `docs/changes-from-labs.md` C27-C29, D17. Not tested on a phone yet; a Master Admin test account is still needed.

17. ~~Login codes for real numbers~~ (8 Dec 2026, `docs/changes-from-labs.md` C31): numbers on Supabase's test list keep their fixed code (no text); every other number gets SAKA's own code by SMSGate (`services/otp.py` `send_own_code`, `check_own_code`; text `loginCode` in `backend/i18n/sms.*.json`; tests `test_otp_own_codes.py`). No Twilio.

18. ~~UC14 Master Admin Dashboard~~ (code done 9 Dec 2026: backend `business/admin_accounts.py` (invite links `POST/GET /master-admin/invites`, cancel; admin list, verify / decline / deactivate `/master-admin/admins/...`; public `GET /auth/invite/{code}` and `POST /auth/invite/sign-up`; `finish_invited_sign_up` in `/auth/verify-otp` makes the account Pending and the link Used only after the right code), `business/crop_changes.py` (change log `GET /master-admin/change-log`, `POST .../{id}/undo`: add / edit / delete / hide / unhide undone, harvest dates recalculated, admins notified), `data/invite_links.py`, tests `test_admin_accounts.py`; app `master-admin/admin-control.tsx` (wf_14, wf_14a; first Master Admin tab), `guest/invite.tsx` (paste the link; wf_21), `guest/admin-sign-up.tsx` (wf_20), `lib/masterAdmin.ts`, "I have an admin invite" on Log In, admin status note on the farmer Home, session re-read when the app comes back). Team decisions 9 Dec 2026 in `docs/changes-from-labs.md` C35 (share + paste links, location on the admin form). Test Master Admin `+639171234569` (must be a Supabase test number). The admin Quick Tour after the first approved login came with UC15. Not done yet: opening `saka://invite/` links directly (needs a development build), not tested on a phone yet.

19. ~~UC15 Quick Tour~~ (code done 9 Dec 2026: backend `business/quick_tour.py` (`POST /tour/seen`; verifying an admin sets `tour_seen` back to false so the admin tour starts at the first approved log in), tests `test_quick_tour.py`; app `state/tour.tsx` (steps per role with the team's `tour.*` texts, the dimmed step card of wf_10, Skip / Next, the guest tour once per phone with Sign Up / End Tour), started from `guest/browse.tsx`, `farmer/_layout.tsx`, `admin/_layout.tsx`; "Replay Quick Tour" on the Help page. Design in `docs/changes-from-labs.md` C39. Accounts made before 9 Dec 2026 have `tour_seen = false`, so they see the tour once.)

**Still open (9 Dec 2026):** real push notifications (development build: EAS + Firebase), the Terms / Privacy Policy / Help texts from the team, registering the SMSGate STOP webhook (public HTTPS backend address), phone testing. Then polish: Large text, offline banners, exact messages from section 5.

Write small tests for the rule engine, harvest date math, OTP limits, auto-clear dates and "fewer than 5".

## 12. Conventions

- Use the exact user-facing messages quoted in this file (translate to Cebu-Bisaya in `ceb.json`; keep English as written).
- No emoji in the UI. Accessible controls (real buttons, labels, ≥44 px).
- Look: colors, corner rounding and shadows in `app/src/components/theme.ts` come from the old Figma draft (frame "01 Welcome – Log In / Sign Up", 5 Dec 2026); icons from the draft are in `app/assets/icons/`. Content still follows the wireframes and this file. Text stays larger than the draft (farmers), and the phone's own font is used (Inter not added).
- Logo: the team's SAKA logo files are in `app/assets/brand/` (brand green `#3F5A36`). App icon = `app_icon_1024`, Android adaptive foreground = `android_adaptive_foreground_1024` on `#3F5A36`, splash = `saka_icon_white` on `#3F5A36`, log in header = `saka_logo_white`, launch screen = `saka_logo_green`, browser tab = `app_icon_rounded_1024`. PNGs in `app/assets/images/` were made from these SVGs; remake them if the logo changes.
- Never put API keys in the app; AI, SMS and push keys live only in the backend `.env`.
- Keep the layer rule: screens → backend business modules → services → data repositories.
