-- Demo mode test users, 8 Dec 2026. Run once in the Supabase SQL Editor.
-- In demo mode (DEMO_MODE=true in backend/.env) every demo push and SMS goes only to users whose
-- SMS subscription is marked is_test. Not in the Lab 12 ERD (docs/changes-from-labs.md A18).
alter table public.sms_subscriptions
  add column if not exists is_test boolean not null default false;

-- To mark a test user (they first subscribe in the app: Settings > SMS Alerts), for example:
--   update public.sms_subscriptions set is_test = true where phone_number = '+639171234567';
