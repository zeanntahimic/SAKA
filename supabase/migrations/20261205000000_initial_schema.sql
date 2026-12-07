-- SAKA initial database schema
-- Built from the Lab 12 ERD (docs/diagrams/erd.png, Lucid page 111) and CLAUDE.md section 6.
-- Table numbers (D1–D24) match the ERD.
--
-- Small differences from the ERD, on purpose:
--   * users.user_id (and every column that points to a user) is a uuid, not a number,
--     because it is the same id as the Supabase Auth user. This makes the security rules simple.
--   * "List<...>" fields are Postgres arrays (text[], numeric[], bigint[]) or jsonb.
--   * change_log.old_details / new_details are jsonb so an undo can put the old values back.
--   * change_log.crop_id has no foreign key, so the log keeps its rows after a crop is deleted.
--   * change_log.admin_id may be empty: when an admin deletes their account the rows stay.
--     Other "done by" columns (verified_by, reviewed_by, ...) are also cleared, not blocked.
--   * Two extra settings tables (app_config, season_months) hold values the labs have not
--     decided yet (CLAUDE.md section 10). Fill them in seed.sql once the team decides.

-- ---------------------------------------------------------------------------
-- Settings tables (not in the ERD; asked for by CLAUDE.md section 10)
-- ---------------------------------------------------------------------------

-- Weather rule engine numbers and other tunable values. Read by the backend.
create table public.app_config (
  key         text primary key,
  value       numeric,          -- null = not decided yet (see the note)
  description text not null
);

-- The usual season months per province, used by the Season Check Service
-- to create rows in season_periods. Months are 1–12; a season can wrap the year (e.g. 11 → 4).
create table public.season_months (
  province    text not null,
  season_type text not null check (season_type in ('rainy', 'dry', 'cool')),
  start_month smallint not null check (start_month between 1 and 12),
  end_month   smallint not null check (end_month between 1 and 12),
  primary key (province, season_type)
);

-- ---------------------------------------------------------------------------
-- D11 Locations
-- ---------------------------------------------------------------------------
create table public.locations (
  psgc_code         text primary key,
  province          text not null,
  city_municipality text not null,
  location_type     text,
  latitude          numeric not null,
  longitude         numeric not null,
  storm_alert_level text not null default 'Clear' check (storm_alert_level in ('Clear', 'Storm'))
);

-- ---------------------------------------------------------------------------
-- D1 Users (farmers, admins and master admins; guests are not stored)
-- ---------------------------------------------------------------------------
create table public.users (
  user_id                 uuid primary key references auth.users (id) on delete cascade,
  phone_number            text not null unique,
  role                    text not null check (role in ('farmer', 'admin', 'master_admin')),
  otp_code                text,
  otp_expires_at          timestamptz,
  wrong_otp_tries         integer not null default 0,
  locked_until            timestamptz,
  created_at              timestamptz not null default now(),
  psgc_code               text references public.locations (psgc_code),
  language                text not null default 'English' check (language in ('English', 'Cebu-Bisaya')),
  text_size               text not null default 'Normal' check (text_size in ('Normal', 'Large')),
  offline_setting         text not null default 'Ask me each time'
                            check (offline_setting in ('Ask me each time', 'Always save offline', 'Never save offline')),
  tour_seen               boolean not null default false,
  terms_accepted          boolean not null default false,
  -- Admin fields (empty for farmers)
  first_name              text,
  last_name               text,
  affiliation             text,
  office_or_organization  text,
  position                text,
  prc_number              text,
  admin_status            text check (admin_status in ('Pending', 'Active', 'Declined', 'Deactivated')),
  invite_id               bigint,       -- foreign key added after invite_links exists
  responsibility_accepted boolean,
  upgraded_from_farmer    boolean not null default false,
  verified_by             uuid references public.users (user_id) on delete set null,
  deactivated_by          uuid references public.users (user_id) on delete set null,
  deactivation_reason     text
);

-- ---------------------------------------------------------------------------
-- D2 Invite links (made by a Master Admin; single use; expire after 7 days)
-- ---------------------------------------------------------------------------
create table public.invite_links (
  invite_id        bigint generated always as identity primary key,
  link_code        text not null unique,
  invitee_name     text,
  invitee_office   text,
  invitee_position text,
  created_by       uuid not null references public.users (user_id),
  created_at       timestamptz not null default now(),
  expires_at       timestamptz not null default now() + interval '7 days',
  status           text not null default 'Unused' check (status in ('Unused', 'Used', 'Cancelled', 'Expired')),
  cancelled_by     uuid references public.users (user_id) on delete set null
);

alter table public.users
  add constraint users_invite_id_fkey foreign key (invite_id) references public.invite_links (invite_id);

-- D16 Notification settings (one row per user, every type on by default)
create table public.notification_settings (
  user_id                 uuid primary key references public.users (user_id) on delete cascade,
  harvest_reminders       boolean not null default true,
  weather_alerts          boolean not null default true,
  planting_season_updates boolean not null default true,
  new_crop_alerts         boolean not null default true,
  suggestion_results      boolean not null default true,
  admin_crop_changes      boolean not null default true,
  admin_undone_changes    boolean not null default true,
  admin_new_suggestions   boolean not null default true
);

-- D22 Quick tours (one tour per role; steps are shown in order)
create table public.quick_tours (
  tour_id      bigint generated always as identity primary key,
  tour_role    text not null check (tour_role in ('guest', 'farmer', 'admin')),
  steps        text[] not null default '{}',
  current_step integer not null default 0,
  is_seen      boolean not null default false
);

-- ---------------------------------------------------------------------------
-- D3 Crops
-- crop_id is "by default" (not "always") so an undo can restore a deleted crop with its old id.
-- ---------------------------------------------------------------------------
create table public.crops (
  crop_id               bigint generated by default as identity primary key,
  name_english          text not null,
  name_filipino         text not null,
  name_cebuano          text not null,
  local_names           text[] not null default '{}',
  description_cebuano   text,
  crop_type             text not null check (crop_type in ('Cereals', 'Vegetables', 'Root crops', 'Fruits')),
  best_season           text not null check (best_season in ('Rainy', 'Dry', 'Both')),
  planting_season_start smallint not null check (planting_season_start between 1 and 12),  -- month number
  days_to_harvest       integer not null check (days_to_harvest > 0),
  ideal_temp_min        numeric,   -- °C
  ideal_temp_max        numeric,   -- °C
  max_rainfall          numeric check (max_rainfall >= 0),  -- mm per day
  photo                 text,      -- path in Supabase Storage
  photo_source          text,
  is_hidden             boolean not null default false,
  last_updated          timestamptz not null default now(),
  check (ideal_temp_min is null or ideal_temp_max is null or ideal_temp_min < ideal_temp_max)
);

-- No two crops may share a name (case-insensitive). Checking a name against
-- the other name columns and local_names is done in the backend.
create unique index crops_name_english_key  on public.crops (lower(name_english));
create unique index crops_name_filipino_key on public.crops (lower(name_filipino));
create unique index crops_name_cebuano_key  on public.crops (lower(name_cebuano));

-- D4 Crop suggestions
create table public.crop_suggestions (
  suggestion_id    bigint generated always as identity primary key,
  farmer_id        uuid not null references public.users (user_id) on delete cascade,
  crop_name        text not null check (btrim(crop_name) <> ''),
  notes            text,
  status           text not null default 'Pending' check (status in ('Pending', 'Approved', 'Rejected')),
  rejection_reason text,
  reviewed_by      uuid references public.users (user_id) on delete set null,
  submitted_at     timestamptz not null default now(),
  crop_id          bigint references public.crops (crop_id) on delete set null  -- set when approved
);

-- D5 Change log (every add/edit/hide/unhide/delete/undo of a crop)
create table public.change_log (
  log_id      bigint generated always as identity primary key,
  -- When an admin deletes their account, their change log rows stay (team decision);
  -- only the link to the deleted account is cleared. (The ERD has NOT NULL here.)
  admin_id    uuid references public.users (user_id) on delete set null,
  crop_id     bigint not null,  -- no foreign key on purpose: the log must outlive a deleted crop
  action      text not null check (action in ('add', 'edit', 'hide', 'unhide', 'delete', 'undo')),
  old_details jsonb,
  new_details jsonb,
  changed_at  timestamptz not null default now(),
  undone_by   uuid references public.users (user_id) on delete set null,
  undo_reason text
);

-- ---------------------------------------------------------------------------
-- Tracking data
-- ---------------------------------------------------------------------------

-- D6 Saved crops (deleting a crop removes it from Saved Crops)
create table public.saved_crops (
  saved_id          bigint generated always as identity primary key,
  user_id           uuid not null references public.users (user_id) on delete cascade,
  crop_id           bigint not null references public.crops (crop_id) on delete cascade,
  saved_at          timestamptz not null default now(),
  available_offline boolean not null default false,
  unique (user_id, crop_id)  -- a crop can be saved only once
);

-- D7 My crops. The same crop may be added more than once (separate plantings).
-- "on delete restrict": a crop that is in anyone's My Crops cannot be deleted.
create table public.my_crops (
  entry_id               bigint generated always as identity primary key,
  user_id                uuid not null references public.users (user_id) on delete cascade,
  crop_id                bigint not null references public.crops (crop_id) on delete restrict,
  planting_date          date not null,
  estimated_harvest_date date not null,   -- planting_date + days_to_harvest (computed by the backend)
  early_harvest_start    date,            -- start of the last 15% of the harvest time
  auto_clear_date        date,
  status                 text not null default 'Growing',  -- see the My Crop Entry state diagram
  available_offline      boolean not null default false,
  check (estimated_harvest_date >= planting_date)
);

-- D8 Offline library (one per user)
create table public.offline_library (
  library_id    bigint generated always as identity primary key,
  user_id       uuid not null unique references public.users (user_id) on delete cascade,
  crops         bigint[] not null default '{}',   -- crop ids kept on the phone
  storage_used  numeric,
  free_space    numeric,
  last_updated  timestamptz
);

-- D9 Calendar events
create table public.calendar_events (
  event_id   bigint generated always as identity primary key,
  user_id    uuid not null references public.users (user_id) on delete cascade,
  crop_id    bigint not null references public.crops (crop_id) on delete cascade,
  event_type text not null check (event_type in
               ('planting date', 'early-harvest window', 'estimated harvest date', 'planting season start')),
  start_date date not null,
  end_date   date,
  color      text
);

-- D10 Season periods (made from season_months by the Season Check Service)
create table public.season_periods (
  season_id   bigint generated always as identity primary key,
  province    text,
  season_type text not null check (season_type in ('rainy', 'dry', 'cool')),
  start_date  date not null,
  end_date    date not null,
  check (end_date >= start_date)
);

-- ---------------------------------------------------------------------------
-- Weather data
-- ---------------------------------------------------------------------------

-- D12 Weather forecasts (7-day hourly forecast from Open-Meteo, one row per fetch)
create table public.weather_forecasts (
  forecast_id        bigint generated always as identity primary key,
  psgc_code          text not null references public.locations (psgc_code) on delete cascade,
  retrieved_at       timestamptz not null default now(),
  hourly_wind        numeric[] not null default '{}',   -- km/h
  hourly_rain        numeric[] not null default '{}',   -- mm per hour
  hourly_temperature numeric[] not null default '{}',   -- °C
  source             text not null default 'Open-Meteo'
);

-- D13 Weather checks (results of "Check Planting" and "Check Harvest")
create table public.weather_checks (
  check_id      bigint generated always as identity primary key,
  user_id       uuid not null references public.users (user_id) on delete cascade,
  crop_id       bigint not null references public.crops (crop_id) on delete cascade,
  entry_id      bigint references public.my_crops (entry_id) on delete set null,  -- harvest checks only
  check_type    text not null check (check_type in ('planting', 'harvest')),
  result        text not null,
  forecast_date timestamptz,
  checked_at    timestamptz not null default now()
);

-- D14 Planting plans (AI). Deleting a crop removes its saved plans.
create table public.planting_plans (
  plan_id               bigint generated always as identity primary key,
  user_id               uuid not null references public.users (user_id) on delete cascade,
  crop_id               bigint not null references public.crops (crop_id) on delete cascade,
  plan_text             text not null,
  expected_harvest_date date,
  forecast_date         timestamptz,
  created_at            timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- Alert data
-- ---------------------------------------------------------------------------

-- D15 Notifications (push and in-app)
create table public.notifications (
  notification_id   bigint generated always as identity primary key,
  user_id           uuid not null references public.users (user_id) on delete cascade,
  notification_type text not null,
  message           text not null,
  send_time         timestamptz,
  status            text not null default 'Scheduled' check (status in ('Scheduled', 'Sent')),
  open_target       text,    -- screen to open when tapped
  source_type       text,
  source_id         bigint
);

-- D17 Harvest reminders (3 days before and on the estimated harvest date)
create table public.harvest_reminders (
  reminder_id   bigint generated always as identity primary key,
  entry_id      bigint not null references public.my_crops (entry_id) on delete cascade,
  reminder_type text not null check (reminder_type in ('3 days before', 'on the date')),
  send_date     date not null,
  status        text not null default 'Scheduled'
);

-- D18 Season alerts
create table public.season_alerts (
  alert_id     bigint generated always as identity primary key,
  psgc_code    text not null references public.locations (psgc_code) on delete cascade,
  crops        bigint[] not null default '{}',
  advice_level text not null check (advice_level in ('Clear', 'Caution', 'Storm')),
  sent_date    date
);

-- D19 Storm alerts
create table public.storm_alerts (
  alert_id    bigint generated always as identity primary key,
  psgc_code   text not null references public.locations (psgc_code) on delete cascade,
  alert_level text not null,
  alert_type  text not null check (alert_type in ('storm alert', 'advisory', 'all-clear')),
  alerted_at  timestamptz not null default now()
);

-- D20 SMS subscriptions (the number can differ from the account number)
create table public.sms_subscriptions (
  subscription_id         bigint generated always as identity primary key,
  user_id                 uuid not null references public.users (user_id) on delete cascade,
  phone_number            text not null,
  is_active               boolean not null default false,
  weather_alerts          boolean not null default true,
  planting_season_updates boolean not null default true,
  harvest_reminders       boolean not null default true,
  subscribed_at           timestamptz,
  verify_code             text,
  code_sent_at            timestamptz,
  wrong_code_tries        integer not null default 0,
  locked_until            timestamptz
);

-- A number can have only one active subscription ("The number is already subscribed").
create unique index sms_subscriptions_active_phone_key
  on public.sms_subscriptions (phone_number) where is_active;

-- D21 SMS messages (retried every 30 minutes, up to 3 tries)
create table public.sms_messages (
  sms_id          bigint generated always as identity primary key,
  subscription_id bigint not null references public.sms_subscriptions (subscription_id) on delete cascade,
  message         text not null,
  language        text,
  tries           integer not null default 0 check (tries between 0 and 3),
  status          text not null check (status in ('Sent', 'Failed')),
  sent_at         timestamptz
);

-- ---------------------------------------------------------------------------
-- Statistics data (anonymous: no user ids)
-- ---------------------------------------------------------------------------

-- D23 Usage events
create table public.usage_events (
  event_id    bigint generated always as identity primary key,
  crop_id     bigint references public.crops (crop_id) on delete set null,
  psgc_code   text references public.locations (psgc_code),
  event_type  text not null,
  search_text text,         -- only for searches that found nothing
  event_date  date not null default current_date
);

-- D24 Usage statistics (daily totals)
create table public.usage_statistics (
  stats_id                 bigint generated always as identity primary key,
  period                   text not null,
  location_filter          text,
  crop_totals              jsonb,
  no_result_searches       jsonb,
  farmers_per_location     jsonb,
  subscribers_per_location jsonb,
  updated_at               timestamptz
);

-- ---------------------------------------------------------------------------
-- Indexes for common lookups
-- ---------------------------------------------------------------------------
create index on public.my_crops (user_id);
create index on public.my_crops (estimated_harvest_date);
create index on public.saved_crops (user_id);
create index on public.calendar_events (user_id, start_date);
create index on public.notifications (user_id, send_time);
create index on public.weather_forecasts (psgc_code, retrieved_at desc);
create index on public.usage_events (event_date);
create index on public.users (psgc_code);

-- Keep crops.last_updated current (the offline library syncs changes since last_updated).
create function public.touch_crop_last_updated() returns trigger
language plpgsql as $$
begin
  new.last_updated := now();
  return new;
end;
$$;

create trigger crops_touch_last_updated
  before update on public.crops
  for each row execute function public.touch_crop_last_updated();

-- ---------------------------------------------------------------------------
-- Row Level Security (RLS)
--
-- The FastAPI backend uses the service key, which skips these rules, and does all the real work.
-- The app (anon key) may only do simple reads and saves that are listed below.
-- A table with RLS on and no rule for an action means the app cannot do that action.
-- ---------------------------------------------------------------------------

create function public.is_active_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.users
    where user_id = auth.uid() and role = 'admin' and admin_status = 'Active'
  );
$$;

create function public.is_master_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from public.users
    where user_id = auth.uid() and role = 'master_admin'
  );
$$;

alter table public.app_config            enable row level security;
alter table public.season_months         enable row level security;
alter table public.locations             enable row level security;
alter table public.users                 enable row level security;
alter table public.invite_links          enable row level security;
alter table public.notification_settings enable row level security;
alter table public.quick_tours           enable row level security;
alter table public.crops                 enable row level security;
alter table public.crop_suggestions      enable row level security;
alter table public.change_log            enable row level security;
alter table public.saved_crops           enable row level security;
alter table public.my_crops              enable row level security;
alter table public.offline_library       enable row level security;
alter table public.calendar_events       enable row level security;
alter table public.season_periods        enable row level security;
alter table public.weather_forecasts     enable row level security;
alter table public.weather_checks        enable row level security;
alter table public.planting_plans        enable row level security;
alter table public.notifications         enable row level security;
alter table public.harvest_reminders     enable row level security;
alter table public.season_alerts         enable row level security;
alter table public.storm_alerts          enable row level security;
alter table public.sms_subscriptions     enable row level security;
alter table public.sms_messages          enable row level security;
alter table public.usage_events          enable row level security;
alter table public.usage_statistics      enable row level security;

-- Anyone, even a guest, can read locations (sign-up picker) and seasons.
create policy "anyone reads locations" on public.locations
  for select to anon, authenticated using (true);
create policy "anyone reads season periods" on public.season_periods
  for select to anon, authenticated using (true);

-- Crops: everyone sees visible crops. Admins and Master Admins also see hidden ones.
-- A user also sees a hidden crop that is in their own My Crops or Saved Crops
-- (it stays in My Crops; Saved Crops shows "No longer available").
create policy "read crops" on public.crops
  for select to anon, authenticated using (
    not is_hidden
    or public.is_active_admin()
    or public.is_master_admin()
    or exists (select 1 from public.my_crops m where m.crop_id = crops.crop_id and m.user_id = auth.uid())
    or exists (select 1 from public.saved_crops s where s.crop_id = crops.crop_id and s.user_id = auth.uid())
  );

-- Users read only their own account row. Changes go through the backend.
create policy "read own user row" on public.users
  for select to authenticated using (user_id = auth.uid());

-- Saved crops: the app may read, save and unsave the user's own crops.
create policy "read own saved crops" on public.saved_crops
  for select to authenticated using (user_id = auth.uid());
create policy "save own crops" on public.saved_crops
  for insert to authenticated with check (user_id = auth.uid());
create policy "unsave own crops" on public.saved_crops
  for delete to authenticated using (user_id = auth.uid());

-- Notification toggles are saved right away from Settings.
create policy "read own notification settings" on public.notification_settings
  for select to authenticated using (user_id = auth.uid());
create policy "update own notification settings" on public.notification_settings
  for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());

-- Read-only access to the user's own records.
create policy "read own my crops" on public.my_crops
  for select to authenticated using (user_id = auth.uid());
create policy "read own offline library" on public.offline_library
  for select to authenticated using (user_id = auth.uid());
create policy "read own calendar events" on public.calendar_events
  for select to authenticated using (user_id = auth.uid());
create policy "read own weather checks" on public.weather_checks
  for select to authenticated using (user_id = auth.uid());
create policy "read own planting plans" on public.planting_plans
  for select to authenticated using (user_id = auth.uid());
create policy "read own notifications" on public.notifications
  for select to authenticated using (user_id = auth.uid());
create policy "read own sms subscriptions" on public.sms_subscriptions
  for select to authenticated using (user_id = auth.uid());

-- Farmers read their own suggestions; active admins read all of them.
create policy "read crop suggestions" on public.crop_suggestions
  for select to authenticated using (farmer_id = auth.uid() or public.is_active_admin());

-- Everything else (invite links, change log, alerts, SMS messages, statistics, settings
-- tables, forecasts, quick tours) has no rule here, so only the backend can use it.
