# SAKA prototype: changes from the labs (after the MVP, 6 Dec 2026; updated 8 Dec 2026)

What the working prototype does differently from, or adds to, the lab documents (Lucid diagrams, Lab 12 ERD) and the wireframes. Use it to update the labs, or to decide that the prototype should change instead.

Each item says where it applies. Sections A–C are decided. Sections D–E are my readings of unclear parts and new wording; the team should confirm them. Sections F–G list what is simplified or not built yet, and what is still owed.

---

## A. Database (Lab 12 ERD, Lucid page 111)

| # | Change | Why | Update in labs |
|---|---|---|---|
| A1 | **New table `push_tokens`** (token_id, user_id → users, token unique, created_at). One user can have several phones; log out removes that phone's token. | Push notifications need each phone's address, and the ERD has no place for it. Team decision, 6 Dec. | ERD: add the table, users 1–many push_tokens. Class diagram: Push Notification Service uses it. |
| A2 | **New table `app_config`** (key, value, description): storm and caution thresholds, `early_harvest_share` 0.15, `planting_window_days` 7, `harvest_window_days` 3. | The rule numbers can be changed without changing code. | ERD: add it, or mention it as a settings table outside the ERD. |
| A3 | **New table `season_months`** (province, season_type, start_month, end_month): Cebu rainy June–Nov, dry Dec–May, cool Dec–Feb. | "Usual season months built into the app" needs a place. | ERD: add it, or mention it next to D10 season_periods. |
| A4 | **`user_id` is a uuid**, the same id as the Supabase Auth user. So is every column that points to a user. | Supabase Auth makes the id; the security rules compare it directly. | ERD: change the type of users.user_id and its foreign keys. |
| A5 | **`change_log.admin_id` may be empty**. When an admin deletes their account, their log rows stay and only the link is cleared. The same applies to the other "done by" columns. | Keeps the history. The ERD has it NOT NULL. | ERD: make admin_id optional. |
| A6 | **`change_log.crop_id` has no foreign key.** | The log must keep its rows after a crop is deleted. | ERD: show it as a plain field, or note it. |
| A7 | **`old_details` / `new_details` are JSON.** An edit stores only the fields that changed (old and new). An add stores all fields in new_details. | Undo (UC14) can put the old values back. | Class diagram: Change Log Entry details are a set of field values. |
| A8 | **"List<…>" fields are Postgres arrays or JSON**, e.g. crops.local_names text[] and weather_forecasts hourly_* numeric[]. | Simplest choice for Postgres. | None (the ERD allowed either). |
| A9 | **`harvest_reminders.status` values:** Scheduled, Sent, Dropped (user turned harvest reminders off), Skipped (harvest date already passed when the reminder came due). | The ERD gives status no values. | ERD or state diagram for Harvest Reminder. |
| A10 | **`my_crops.status` values:** only "Growing" and "Keeping Track" are stored. "In Early-Harvest Window", "Ready to Harvest" and "Auto-Clear Warning" are worked out from the dates each time. | Stored stages would go out of date every day. | My Crop Entry state diagram: note that these states come from the dates. |
| A11 | **Dropped notifications are not saved.** `notifications.status` is only Scheduled or Sent. A type the user turned off is never written. | The state "Dropped" exists in the Notification state diagram but has no row. | Notification state diagram: Dropped ends without a record. |
| A12 | **`notification_type` values in use:** harvest reminder, auto-clear warning, auto-cleared, harvest date changed, new crop, admin crop change, storm alert, storm advisory, all-clear, season alert, sms failure. | The ERD gives no list. | ERD or Notification class: list the types. |
| A13 | **`usage_events.event_type` values:** crop view, search no results, save, add to My Crops, harvested, removed, auto-cleared, weather check. | Same as above. | Usage Event class: list the types. |
| A14 | **Weather forecast hours start at midnight** (Philippine time) of the day the forecast was retrieved. There is no column for this; it follows from how Open-Meteo is asked. | Needed to match hourly values to dates. | Optional note on D12. |
| A16 | **`sms_messages` (D21) has more columns** (migration `20261208000000_sms_gateway.sql`): user_id, phone_number, purpose (storm alert, season alert, harvest reminder, test, ...), mode (mock / local / cloud), gateway_message_id, error, next_try_at, created_at, updated_at. `subscription_id` may be empty (admin test texts). `status` values are now the gateway states: queued, pending, sent, delivered, failed, mocked (the ERD had Sent / Failed). `tries` counts the 30-minute tries (at most 3). | The SMS gateway gives each text an id and a state that changes later; retries need a due time. Team decision (Zeann), 8 Dec: add columns, keep the ERD names. | ERD: add the columns and the status values to D21. |
| A17 | **`sms_subscriptions` (D20) has more columns:** language ('en' / 'ceb'), psgc_code (→ locations), created_at, updated_at. `user_id` may be empty (for a later number that is not an account). Language and location follow the account when the user changes them in Settings. | Each text goes out in the subscriber's language, to the right place. Same decision, 8 Dec. | ERD: add the columns to D20; make user_id optional. |
| A18 | **`sms_subscriptions.is_test`** (boolean, default false; migration `20261208010000_demo_test_subscribers.sql`). Marks the test users who get demo-mode alerts. Set in the SQL Editor. | Demo mode must never reach real farmers (B12). | Not needed in the labs (showcase tool), or note it on D20. |
| A15 | **Not used yet:** D8 `offline_library` (the phone keeps its own copy, see F3), D9 `calendar_events` (UC17 not built), D22 `quick_tours`, D24 `usage_statistics`. | Later use cases. | None yet. |

---

## B. Team decisions (numbers and rules not written in the labs)

| # | Decision | Date | Where in labs |
|---|---|---|---|
| B1 | **Caution level:** wind ≥ 39 km/h, or rain ≥ 7.5 mm per hour for 2 hours. | 5 Dec | Weather Rule Engine (Lucid p. 23), UC9, UC11, UC12 |
| B2 | **Cebu season months:** rainy June–November, dry December–May, cool (Amihan) December–February. One set for the whole province (limitation: southern Cebu is climate Type III; northern Cebu, Bantayan and Camotes are Type IV). | 5 Dec | Season Period, UC17 |
| B3 | **Planting check rule ("strict"),** over the next 7 days: Storm → Not Recommended. Caution, or any day outside the crop's ideal values → Moderately Recommended. Clear and every day ideal → Recommended. A day is ideal when its **average temperature** is within the ideal range and its **total rain** ≤ max_rainfall (mm/day). | 5 Dec | Weather Rule Engine "Checking Planting" (p. 23), UC9 sequence (p. 45) |
| B4 | **Harvest check storm window:** the next **3 days**, the same as the storm alerts. | 5 Dec | Weather Rule Engine "Checking Harvest", UC9 |
| B5 | **Real push needs a "development build".** Expo Go on Android cannot receive push since Expo SDK 53. Until the team makes one, notifications are saved and shown in the Alerts screen only. | 6 Dec | Push Notification Service, UC5, Lab 11 (technology) |
| B6 | **First crops** (team data): White corn, Eggplant, Okra, Pechay, Mustard. | 5 Dec | Seed data / crop list |
| B8 | **SMS gateway = SMSGate** ("SMS Gateway for Android", the Android-to-SIM gateway of Lab 11). `SMS_MODE` in `backend/.env` chooses: **cloud** (default, SMSGate's cloud server, works from any network), **local** (the gateway phone on the same Wi-Fi) or **mock** (nothing sent). Switching needs only a `.env` change and a backend restart. | 8 Dec | Lab 11 (technology), SMS Service (Lab 12) |
| B9 | **SMS retries, both kinds:** a network error or gateway error 5xx is tried again right away up to 2 times (never on 4xx); a text that still fails is tried again every 30 minutes, at most 3 tries in all, then the push + banner. Many texts go out one at a time, 2 seconds apart (`SMS_SEND_DELAY_SECONDS`). | 8 Dec | SMS Message state diagram, UC5/UC11/UC12 exceptions |
| B10 | **SMS subscription, simple version for now:** subscribe at sign-up or in Settings (the account's own number, all three types on), unsubscribe in Settings. Not yet: another number with a code, choosing types, the STOP reply. | 8 Dec | UC10 (Lucid p. 46), SMS Subscription state diagram |
| B11 | **SMS copies for every lab type:** storm alert (per-crop advice), storm advisory (no planted crops: planting not recommended), all-clear, planting season alert, harvest reminders (also harvest date changed and the auto-clear warning), planting and harvest check results. Each goes only to active subscribers who chose that type (weather alerts / planting season updates / harvest reminders), admins included. | 8 Dec | UC5, UC9, UC11, UC12 |
| B12 | **Demo mode for the showcase** (`DEMO_MODE=true` in `backend/.env`; off by default). Admins get Settings > Demo mode: **simulate weather** (location + typhoon / heavy rain / clear) fed to the real storm rules (UC12) and, while on, to Home and the planting/harvest checks (UC9); **send seasonal notification now** (UC11) for a chosen month; **reset demo** (back to Open-Meteo). Every demo push and SMS starts with "[DEMO]" and goes only to test users (A18). Thresholds and rules unchanged; the scenario values are taken from them. Demo runs keep their own storm level, write no storm_alerts / season_alerts rows, and the real scheduled jobs keep using real forecasts. Kept in memory: restarting the backend resets the demo. When off, the routes answer 404 and the screen is hidden. | 8 Dec | Not in the labs (showcase tool) |
| B7 | **Crop list of 20** (team list): Lettuce, Pechay, Alugbati, Okra, Cowpea, String beans, Mungbean, Eggplant, Ampalaya, Tomato, Cabbage, Squash, Carrot, White corn, Garlic, Potato, Rice, Sweet potato, Taro, Cassava. Mustard removed. Filipino/Cebuano names filled in by Claude, to be checked. | 7 Dec | Seed data / crop list |

---

## C. Changes from the wireframes (and the old Figma draft)

| # | Screen | Change | Why |
|---|---|---|---|
| C1 | wf_19 Add / Edit crop | **One "Days to harvest" field**, not min and max. | Labs and ERD have one `days_to_harvest`; the labs come first. |
| C2 | wf_19 Add / Edit crop | Added fields the labs require: planting season start (month), local names, max rainfall. "How to grow" is `description_cebuano`. All four crop types and "Both" season are offered. | Labs (UC6, CLAUDE.md "Crops"). |
| C3 | wf_04 Crop details | "Check planting" is a button. The result appears after tapping, with the forecast date and a one-line reason. | UC9 trigger: the farmer taps "Check Planting". |
| C4 | wf_02 Home | **Not shown yet:** farmer's name (sign-up does not ask for it), weather words and pictures such as "Partly cloudy" (the forecast's weather code is not saved), "+ Suggest a crop" (UC7). The bell is a labelled "Alerts" button. | Missing data or later use cases. |
| C5 | wf_02 Home | The **storm box** uses SAKA's own thresholds for the next 3 days. It is red for Storm, orange for Caution, and hidden when Clear. There are no PAGASA signals. | CLAUDE.md: SAKA thresholds only. |
| C6 | wf_02 Home | The **four-day forecast** is only displayed; every check still uses 7 days. | CLAUDE.md section 10. |
| C7 | wf_02 Home | "In season this month" advice tags reuse the seasonal alert words: Good time to plant, Plant with care, Wait before planting (7-day level). | Same words as UC11. |
| C8 | wf_18 Check harvest | The text uses one estimated date ("Your estimated harvest date is Dec 9, in 3 days"), not a "30 to 45 days" range. | One days_to_harvest (C1). |
| C9 | wf_07 Alerts | Opened from Home. A text that failed 3 times shows as an "SMS not sent" alert, and for 3 days as the banner "We couldn't text you this alert..." at the top. | Built with UC10, 8 Dec. |
| C10 | wf_11 Crop database | "In N My Crops" counts and Delete are not shown yet. | Later step. |
| C11 | Look | Colors, rounding and shadows come from the old Figma draft (frame "01 Welcome"). Text is larger than the draft. The phone's own font is used (no Inter). The logo is from the team's files. | CLAUDE.md conventions. |
| C12 | wf_03 Search | The three filters (season, crop type, harvest time) are dropdown buttons instead of rows of chips. Only one value per filter can be chosen, so the list opens only when tapped; "Any" turns a filter off. | Requested by Zeann, 6 Dec. |
| C13 | Crop Calendar (no wireframe) | Opened with a calendar icon at the top right of Home, next to the Alerts bell (the labs say "main menu", but the wireframe's bottom menu already has 5 tabs, the most Android allows; chosen by Zeann, 6 Dec). Top to bottom: filter dropdowns (crop, event, season) with "Clear all", the month with season bands, the day grid and the legend, the chosen day's events, then the Upcoming list. Marks: dot = planting date, bar = early-harvest window, square = harvest date, ring = planting season start. Color = the My Crops crop; Saved Crops are gray. | Built from CLAUDE.md "Crop Calendar" and Lucid p. 92, 6 Dec. |
| C14 | Crop Calendar data | The `calendar_events` table (D9) is not filled. The app works out the same events from the My Crops and Saved Crops lists kept on the phone, so the calendar also works offline and is never out of step. `season_periods` (D10) is filled by the backend's Season Check Service (last, this and next year). | Simpler; same event types and names as D9. |
| C16 | wf_02 Home: Alerts | Alerts is the bell icon at the top right (Figma draft "02 Home"), with a red count of alerts that arrived since Alerts was last opened on this phone (kept on the phone; the database has no "opened" field). | |
| C17 | wf_09 Settings | One screen in the CLAUDE.md order: account card, Notifications (switches saved right away), SMS Alerts, My Location, Offline Library, Language, Text Size, Account, Terms / Privacy / Help. Account, My Location and Offline Library open their own pages. Guests get Language, Text Size and Terms / Privacy / Help (button on the guest crop list). | Built 6 Dec. |
| C18 | Settings: parts left for later | ~~SMS Alerts row says "Coming in a later update" (UC10).~~ Done 8 Dec (C21). Change phone number is shown but cannot be opened yet. Terms, Privacy Policy and Help are placeholder pages until the team writes them. "Replay Quick Tour" comes with UC15. | Team decisions (Zeann), 6 Dec. |
| C19 | Offline Library | Storage used = everything SAKA keeps on the phone; free space from `expo-file-system` (installed 6 Dec, approved). A crop switched off (in Saved Crops or My Crops, and not on in the other) is taken out of the crop copy on the phone. "Remove all" switches every crop off; the lists and calendar dates stay. Crops that are in neither list stay in the phone copy for offline search (MVP simplification). | |
| C20 | AI Planning Assistant: provider and plan format | AI = **Qwen on OpenRouter** (free models), with **Gemma on Google AI Studio** as automatic backup when Qwen fails or its daily free limit is used up; both called with `httpx`, no new library. Keys and model names in `backend/.env`. `planting_plans.plan_text` holds the plan as JSON (summary, planting date, dated steps) so the app can draw the wf_06 timeline without a new column. The expected harvest date is computed by SAKA (planting date + days_to_harvest), not by the AI. One saved plan per farmer and crop. | Decision (loui), 7 Dec. |
| C21 | Settings > SMS Alerts (no wireframe page) | The row shows "On: [number]" or "Off" and opens a page: what SMS alerts are, that they are free, and one button: "Subscribe to SMS alerts" or "Unsubscribe" (asks first: "Stop SMS alerts? You will still get push notifications."). | Simple version (B10), 8 Dec. |
| C22 | Admin Settings > Test SMS (new, admins only) | A number field (empty = the admin's own number), "Send test SMS", the gateway status (local: the phone's /health; cloud: "cloud mode"), and the text's state, asked again every 4 seconds until delivered or failed. Backend: POST /admin/sms/test, GET /admin/sms/status/{id}, GET /admin/sms/health. | Asked for in the SMS task, 8 Dec. Not in the labs: an admin tool for checking the gateway. |
| C23 | Admin Settings > Demo mode (new, only with DEMO_MODE=true) | Location list (with the number of test users), Typhoon / Heavy rain / Clear, "Simulate weather", what is simulated now, a month list and "Send seasonal notification now", the result in one sentence, "Reset demo" (asks first). | Asked for the showcase, 8 Dec (B12). |
| C24 | wf_09 Settings: notifications | **One "Push notifications" switch** instead of one switch per type. It turns every type of the user's role on or off together (admins: the admin types too). The database still keeps one value per type (`notification_settings`), so per-type switches can come back without a database change. Not affected: the rejected-suggestion pop-up and the "SMS not sent" notice (always shown). SMS has its own Subscribe / Unsubscribe page (C21). | Decision (Zeann), 8 Dec. Labs (UC13, CLAUDE.md "Notifications") say per-type toggles: update UC13 and wf_09, or go back. |
| C15 | Crop Calendar: tapping an event | A My Crops event opens the My Crops list (there is no screen for a single entry). A Saved Crops event opens the crop's details. | |
| C25 | Suggest a Crop: same crop from several farmers | Follows wf_12 ("Suggested by N farmers") instead of the lab rule that a second farmer only sees "This crop has already been suggested.". Each farmer who suggests a crop gets their own `crop_suggestions` row (no new table or column); the admin sees the Pending rows with the same name (any letter case) as one request with a farmer count, and approving or rejecting it answers every one of those farmers. "This crop has already been suggested." now means **the same farmer** suggested it before. Only the first suggestion of a crop notifies the admins. | Team decision (cielo), 8 Dec. |
| C27 | wf_13 Statistics: periods and contents | Follows the labs (Figures 16.2.2, 83), not the wireframe: periods **This week / This month / This year / All time** (wireframe: 7 days, 30 days, Season) and a **city or municipality** picker ("All Cebu" first). The page also has what the activity diagram lists and the wireframe leaves out: most-viewed crops, farmers and SMS subscribers per city/municipality, the crop table (tap a crop for its details) and "Download report". The four boxes are the wireframe's (Crop views, In My Crops, Plans made, Weather checks). | Team instruction (cielo), 8 Dec: "for UC16 follow the lab". |
| C28 | Download report (UC16) | The app asks PDF or CSV, the backend makes a **one-time link (5 minutes)** and the phone's browser downloads the file (no new app library; works in Expo Go). The report states the period, place, when the totals were updated, who made it ("Name (Admin)" / "(Master Admin)") and when. PDF made with `reportlab` (CLAUDE.md tech stack). | 8 Dec. |
| C29 | Master Admin screens (before UC14) | A Master Admin now opens `master-admin/` with two tabs: **Statistics** (same page as the admins', Figure 16.2.3) and **Settings** (language, text size, Terms/Privacy/Help, log out). The Admin Control tab comes with UC14. | 8 Dec. |
| C26 | Suggest a Crop: "Approve and add" | Approving opens the Add Crop form with the suggested name filled in. The request becomes Approved only when the crop is saved (`POST /crops` with `suggestion_ids`); if the admin leaves the form, it stays Pending. The farmers who suggested it get "Your suggested crop ... was added. Tap to see it." instead of the general "New Crop Alert!". | Team decision (cielo), 8 Dec. |
| C30 | wf_11 / wf_11a Delete crop | Follows wf_11: **each row of the Crop Database list has a red "Delete" button** (also in the bottom bar of the Edit Crop screen, next to Save). It asks first with the wf_11a pop-up ("Delete [crop]? Farmers will no longer see this crop..."). A crop in any farmer's My Crops is refused with "This crop is in a farmer's My Crops. Hide it instead." The change log keeps the whole crop as old details, for Undo (UC14). Other Active admins are notified; farmers are not. Hide/Show stays the "Show to farmers" switch on the Edit screen. | Easy to find (first test: the button inside Edit was missed). |
| C31 | Login codes for real numbers | Supabase Auth still logs people in, but Supabase has no SMS company set up (its Twilio setting is only a filler). For a number that is not on Supabase's test list, the backend makes the 6-digit code itself, keeps only its hash in `users.otp_code` / `otp_expires_at` (ERD D1 fields, 5 minutes), and texts it through SMSGate like the alerts (`sms_messages.purpose = 'login code'`, code hidden in the saved copy, never retried). A right code marks the number verified in Supabase Auth and logs the person in. Supabase test numbers still get no text (no load used). Same 60 s / 5 tries / 15 min rules. Needs `SMS_MODE` cloud or local. | Team decision (Zeann), 8 Dec. |
| C32 | Test SMS: pick an account | The admin Test SMS screen lists the 50 newest accounts (number partly hidden, e.g. +63995****571, name for admins, role) to send the test text to, besides typing a number. Admins can therefore text any account a fixed test message; the full number never reaches the app (`GET /admin/sms/recipients`, `POST /admin/sms/test` with `user_id`). | Team decision (Zeann), 8 Dec. |
| C33 | Crop details "How to grow" | New optional column `crops.description_english` (not in the Lab 12 ERD D3, which has only `description_cebuano`; migration `20261209000000_crop_description_english.sql`). English users see `description_english`, Cebuano users see `description_cebuano`; a crop with no text in the user's language shows no card (no English shown to Cebuano users). Admins fill both on Add / Edit Crop. The 20 English texts come from the team's SAKA Crop Database (sheet Descriptions). | Team decision (Cielo), 9 Dec. |
| C34 | Statistics are current (UC16) | The labs say totals are updated **once a day**. Now the totals are added up again **every time the Statistics page or a report (PDF/CSV) is opened**, so a crop added, harvested or removed a minute ago is counted right away. While the Statistics page or a crop's details are open, they load again **every 30 seconds** by themselves, and the page shows the time of the last update ("Totals updated Dec 9, 9:42 AM"); the 6:00 AM run still saves them too. Privacy rules unchanged ("fewer than 5", no names). | Team decision (Cielo), 9 Dec: statistics should work in real time, for testing and the demo. |
| C35 | UC14 invite links and admin sign-up | The Master Admin shares the invite link (`saka://invite/<code>`) with the phone's **Share** menu. Expo Go cannot open such links, so the invitee taps **"I have an admin invite"** on the Log In screen and **pastes** the link (or only the code); once there is a development build the link can open the app directly. The admin sign-up form (wf_20) also asks for the admin's **location** (province, city/municipality), because admins use farmer features (Calendar, weather) that need one. The account becomes a Pending admin and the link Used **only after the right code**, so leaving earlier keeps the link Unused and a farmer stays a farmer. Deactivation stops admin access at once (every request checks the status); the app shows the farmer screens. Test Master Admin: +639171234569 (Supabase test number). | Team decision (Cielo), 9 Dec. |
| C36 | Admins use farmer features ("Farmer view") | CLAUDE.md section 4 says Active admins get all farmer features, but no wireframe shows how. The admin app keeps its own tabs (Crops, Requests, Stats, Settings); a **"Farmer view"** button on the Crop Database screen and in admin Settings opens the farmer screens (Home, Crops, My Crops, AI Planner, Calendar, Suggest a Crop, Saved Crops, checks). There, the farmer Home shows **"Back to Admin Dashboard"**. Not more tabs: seven would be too small for the large-button design. The backend already allowed it (Active admins have farmer access). | Team decision (Cielo), 9 Dec. |
| C37 | Weather descriptions on Home ("Partly cloudy", "Rain", "Thunderstorm") | Requested by the team 9 Dec 2026 so farmers can read the forecast, like the old Figma draft (words + pictures). Open-Meteo's hourly `weather_code` (WMO code) is now saved in a new list `weather_forecasts.hourly_weather_code` (migration `20261209010000_weather_codes.sql`, not in the Lab 12 ERD). `services/weather_data.describe()` turns it into one of 12 kinds of weather, shown in everyday words farmers use ("Sunny", "Sun and clouds", "Light rain", "Rain on and off", "Thunderstorm"; after dark "now" says "Clear night" or "Some clouds"); a day gets the worst weather of its hours (like Open-Meteo's daily summary). Forecasts without codes (older rows, demo mode) are described from the rain and wind numbers only. Shown with a symbol (no emoji) on the Home weather card for now and the next 4 days. Only for showing: the rule engine (Clear / Caution / Storm, Recommended...) does not use it. Cebuano words written by Claude, in the review sheet. |
| C38 | SMS to another number, SMS types, STOP reply (UC10) | Built as the labs say, with these choices: a number waiting for its code is a row in `sms_subscriptions` with `is_active = false` and `code_sent_at` set (`verify_code` keeps only the code's hash); the old subscription keeps working until the new number's code is right. The STOP reply comes through SMSGate's `sms:received` webhook at `POST /sms/incoming?token=...`: the secret token in `backend/.env` (`SMS_WEBHOOK_TOKEN`) stops strangers from turning off someone's texts. STOP, UNSUBSCRIBE and the Cebuano HUNONG all count. The confirmation text has no STOP line and is never retried. | Team request 9 Dec 2026 ("do all that is missing"). The webhook needs the backend on a public HTTPS address, registered once with SMSGate. |
| C39 | Quick Tour look and storage (UC15) | wf_10 highlights one part of Home at a time. SAKA's tour opens the screen each step talks about (Home, Crops, My Crops, Planner, Settings...), dims it, and shows the step card above the tab bar ("STEP 2 OF 7", the team's `tour.*` text, dots, Skip / Next), instead of drawing a frame around each part. The farmer tour has the 7 parts the labs list (wf_10 shows 5). Whether the tour was seen is `users.tour_seen` (D1); the D22 `quick_tours` table has no user column, so it is not used. Verifying an admin sets `tour_seen` back to false, so the admin tour starts at the first approved log in. The guest tour is remembered on the phone ("once per device"). Two admin steps (alerts, settings) use new texts written by Claude. | Team request 9 Dec 2026 ("do all that is missing", the Quick Tour last). |

---

## D. My readings of unclear parts (please confirm or correct)

| # | Item | What the prototype does |
|---|---|---|
| D1 | "Rain ≥ 15 mm per hour **for 2 hours**" | Counts only 2 hours **in a row**. |
| D2 | Harvest-time filter groups (UC2) | 1 week ≤ 7 days, 2 weeks ≤ 14, 3 weeks ≤ 21, 1 month ≤ 30, more than 1 month > 30. |
| D3 | Early-harvest window ("last 15%") | Starts `ceil(days × 0.15)` days before the harvest date. For example, 35 days gives 6 days before. |
| D4 | "Crop already exists." | Checks the new crop's English, Filipino and Cebuano names against the same three names of every other crop, hidden ones too, ignoring letter case. Local names are not checked. |
| D5 | "All admins get a push" on crop changes | Every other **Active** admin. The admin who made the change is not notified. |
| D6 | "New Crop Alert!" | Sent to farmers and admins when a crop is **added as visible**. It is **not** sent when a hidden crop is unhidden later. |
| D7 | `days_to_harvest` changed | Every My Crops entry of that crop gets new dates and reminders. The owner gets "Harvest date changed", which uses the harvest_reminders setting. |
| D8 | Missed reminders (backend off at 6 AM) | The scheduler still runs if it starts again within 3 hours. Otherwise missed reminders go out at the next run, with the days counted again. Reminders for a harvest date that has passed are skipped. A crop added after 6 AM on its harvest day gets no "on the date" reminder. |
| D9 | Weather forecast refresh on demand | A saved forecast younger than 3 hours is reused. Older → a new fetch. If the fetch fails → the last saved one, with its date. |
| D10 | Storm on Home / Check harvest | "Storm expected [weekday]" uses the first storm hour in the next 3 days. |
| D12 | SMS length with the team's Cebuano STOP line | Every text is at most 160 characters with the STOP line, and the text before it at most 136. The team's Cebuano STOP line ("Tubaga og STOP aron mohunong", 28 characters) is longer than the English one, so Cebuano texts get at most 131. A longer text is replaced by the short "open the app" text, never split. |
| D13 | SMS and the push switches | The SMS types are separate from the push switches: someone who turned weather pushes off but keeps weather SMS still gets the text. The "SMS not sent" notice cannot be turned off. The auto-cleared message ("[crop] was removed") has no SMS copy (it is not a reminder). |
| D14 | Check results by SMS | Planting and harvest check results are texted to subscribers (B11), while their push copy is still not built. The harvest-check text names the My Crops planting date and the estimated harvest date, so a far-off harvest never reads as "harvest now". |
| D15 | AI models in use (backend/.env) | The free Qwen model on OpenRouter is gone, so OpenRouter now uses free **Gemma** (`google/gemma-4-31b-it:free`) and Google AI Studio uses **`gemini-flash-lite-latest`** (the free Gemma there was overloaded). The models are set in `.env` only; the team should confirm (C20 said Qwen first, Gemma backup). |
| D16 | Demo mode readings | "Seasonal notification for a chosen season" = the crops whose planting season starts in a chosen **month** (that is how UC11 works). Storm demo alerts go to test users **living in the chosen location**; the season demo goes to every test user, with their own location's forecast (simulated if one is on). Simulating a storm while a demo storm alert is active sends nothing (as with real weather); simulate "Clear" to send the all-clear. SMS texts can now contain "[" and "]" (GSM-7 extension characters, counted as 2 of the 160). |
| D17 | Statistics readings (UC16) | "This week" starts on Monday. A count of **0 is shown as 0**; only 1 to 4 become "fewer than 5". "In Saved Crops" and "In My Crops now" are how many there are on the day of the totals (not per period); the other counts are events in the period. "Is there data for the period?" = any event in the period. Guest crop views (no city) count only in "All Cebu". The totals are saved per period and place in `usage_statistics` at 6:00 AM, so the page shows the state of that morning ("Totals updated ..."). |
| D11 | Pending admin (`access.py`) | A Pending, Declined or Deactivated admin gets farmer features only. Still open: what a Pending admin who never had a farmer account may use. |

---

## E. Wording added (not quoted in the labs; translate later)

- Planting check reasons:
  - "Within [crop]'s ideal range. A good time to plant."
  - "Strong wind or heavy rain is possible. Plant with care."
  - "N days are outside [crop]'s ideal temperature or rainfall. Plant with care."
  - "A storm is forecast. Wait before planting."
- No forecast at all: "The weather forecast is not available right now. Please try again later."
- Old forecast in use: "We couldn't get a new forecast. Using the last saved forecast from [date]."
- Check harvest headlines: "Ready to harvest", "Harvest early", "Not ready yet". Storm box: "Strong winds or heavy rain are forecast."
- Harvest reminders:
  - "Pechay is ready to harvest today."
  - "Okra will be ready to harvest in 3 days (Dec 8)."
  - Combined: "Ready to harvest today: Pechay, Okra. In 3 days (Dec 8): White corn."
- Auto-clear removal: "[crop] was removed from My Crops."
- Changed harvest time: "The harvest time of [crop] was updated. New estimated harvest date: [date]."
- New crop: "New Crop Alert! [crop] is now in SAKA." Admins: "[Admin name] added / edited / hid / unhid [crop]."
- Two admins editing: "Another admin changed this crop. Please review the latest version."
- Form errors: "Please check the highlighted details.", "Please fill this in.", "Another crop already has this name."
- SMS texts (backend `backend/i18n/sms.en.json` / `sms.ceb.json`; the team's `sms.*` texts are used where they exist, the rest need the team's check):
  - "SAKA: [crop] will be ready to harvest in [N] days ([date])." (missed reminders, not 3 days)
  - "SAKA: Ready to harvest today: [crops]. Coming soon: [crops]. See the app for more."
  - "SAKA: The harvest time of [crop] changed. New harvest date: [date]."
  - "SAKA: Did you harvest [crop]? It will be removed from My Crops in 7 days."
  - "SAKA: Harvest check for [crop] (planted [date]): [result]. Harvest date: [date]."
  - Storm alert advice when the crop list is too long: "Harvest mature crops early and protect the rest".
  - "SAKA test message. SMS alerts are working."
- SMS Alerts page and Test SMS screen texts (22 new keys, in `docs/translations/cebuano_review.csv`).

---

## F. Simplified in the MVP (works, but not the full lab version yet)

| # | Item | Now | Full version |
|---|---|---|---|
| F1 | Push notifications | Saved and shown in Alerts. The sender and phone registration are ready. | Development build + Expo/EAS project + Firebase (B5). |
| F2 | SMS | Real texts through SMSGate (cloud or local) or mock (B8). Simple subscription (B10). | Another number with a verification code, choosing SMS types, the STOP reply (needs SMSGate's webhook, which needs a public HTTPS address for the backend). |
| F3 | Offline library | The phone keeps its own copy of visible crops with delta sync (8 Dec 2026): it downloads only crops changed since the newest `last_updated` it received, or missing on the phone, and drops hidden and deleted crops. Saved Crops and My Crops lists are kept on the phone too; storage numbers and per-crop toggles are in Settings (UC13). | D8 `offline_library` table (not filled; the phone copy is used instead). |
| F4 | "Not enough storage" check | Not done; offline access is always allowed. | Needs `expo-file-system` (ask the team). |
| F5 | Languages | English screens and messages only. AI plans stay English as decided. | `ceb.json` and Cebuano messages. |
| F6 | Locations | 10 demo Cebu locations (PSGC codes), province Cebu only. | Full PSGC list. |
| F7 | Admin accounts | Made directly in the database (test admin `+639171234568`). | Invite links + Master Admin approval (UC1, UC14). |
| F8 | Admins using farmer features | Admin app has Crops and Settings only. | Admins also get all farmer screens. |
| F9 | Auto-clear warning buttons | "Harvested" and "Keep Tracking" are on the My Crops screen. | Also as buttons inside the push. |
| F10 | Development helpers | "Test log in" and "Test log in (admin)" buttons (development builds only). | Remove before release. |

---

## G. Not built yet (later steps) and data still owed

**Use cases still to build:**
- UC10 SMS Alerts: the rest (see F2)
- UC14 Master Admin Dashboard, including invite-link admin sign-up
- UC15 Quick Tour

**Parts of built use cases:**
- UC6: photo upload, "In N My Crops" counts.
- UC1: farmer Quick Tour after sign-up.

**Data the team still owes:**
- Real `max_rainfall` for every crop (all placeholders).
- Rice's ideal minimum temperature (the list says only "up to 35 °C"); Alugbati, Garlic and Cassava have none.
- Cool-weather crops (Pechay 18–22 °C, Lettuce, Cabbage, Carrot, Potato, Tomato) need checking: every forecast day in Cebu is 25–31 °C, so their planting check is never "Recommended".
- A native speaker's check of the Filipino/Cebuano names of the 16 crops added 7 Dec 2026 (list in `supabase/seed.sql`).
- One Master Admin account per team member.
- ~~The AI provider (Gemini assumed).~~ Decided 7 Dec: Qwen (OpenRouter) with Gemma (Google AI Studio) as backup, see C20.
- ~~An English "How to grow" text~~ Added 9 Dec, see C33. Still needed: the Cebuano translations (`description_cebuano`) of the 20 descriptions.
