-- SAKA: table permissions (grants)
-- New Supabase projects do not give the API roles access to tables made with SQL,
-- so every table needs an explicit grant. Two layers work together:
--   1. GRANT decides which actions a role may try on a table at all.
--   2. Row Level Security (first migration) decides which rows those actions may touch.
--
-- Roles:  service_role  = the FastAPI backend (secret key). Full access.
--         anon          = the app before log in (guest).
--         authenticated = the app after log in.

grant usage on schema public to anon, authenticated, service_role;

-- Backend: everything.
grant all on all tables in schema public to service_role;
grant usage, select on all sequences in schema public to service_role;
grant execute on all functions in schema public to service_role;

-- App, guest or logged in: read crops, locations and seasons.
grant select on public.crops, public.locations, public.season_periods to anon, authenticated;

-- App, logged in: read the user's own records (RLS limits the rows).
grant select on
  public.users,
  public.saved_crops,
  public.my_crops,
  public.offline_library,
  public.calendar_events,
  public.weather_checks,
  public.planting_plans,
  public.notifications,
  public.notification_settings,
  public.sms_subscriptions,
  public.crop_suggestions
to authenticated;

-- App, logged in: save and unsave crops, and flip notification toggles.
grant insert, delete on public.saved_crops to authenticated;
grant usage on sequence public.saved_crops_saved_id_seq to authenticated;
grant update on public.notification_settings to authenticated;

-- Fix for the "read crops" rule from the first migration: it looked inside my_crops and
-- saved_crops directly, which guests are not allowed to read, so the guest crop list
-- failed with "permission denied". The check now runs inside a helper function instead.
create function public.user_tracks_crop(p_crop_id bigint) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.my_crops    where crop_id = p_crop_id and user_id = auth.uid())
      or exists (select 1 from public.saved_crops where crop_id = p_crop_id and user_id = auth.uid());
$$;

drop policy "read crops" on public.crops;
create policy "read crops" on public.crops
  for select to anon, authenticated using (
    not is_hidden
    or public.is_active_admin()
    or public.is_master_admin()
    or public.user_tracks_crop(crop_id)
  );

-- The RLS helper functions are called inside the policies.
grant execute on function public.is_active_admin(), public.is_master_admin(), public.user_tracks_crop(bigint)
  to anon, authenticated;
