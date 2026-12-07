-- SMS gateway (SMSGate), 8 Dec 2026. Run once in the Supabase SQL Editor.
-- Team decision 8 Dec 2026: add columns to the Lab 12 ERD tables D20 sms_subscriptions and
-- D21 sms_messages instead of making new tables (docs/changes-from-labs.md D1). ERD names are kept.

-- D20 sms_subscriptions -----------------------------------------------------------------------------
-- user_id may be empty later (a number that is not an account, e.g. a parent's phone);
-- language and location are kept on the subscription so each text follows the subscriber.
alter table public.sms_subscriptions
  alter column user_id drop not null,
  add column if not exists language   text not null default 'en' check (language in ('en', 'ceb')),
  add column if not exists psgc_code  text references public.locations (psgc_code) on delete set null,
  add column if not exists created_at timestamptz not null default now(),
  add column if not exists updated_at timestamptz not null default now();

-- Existing subscriptions take the account's language and location.
update public.sms_subscriptions s
set language  = case when u.language = 'Cebu-Bisaya' then 'ceb' else 'en' end,
    psgc_code = u.psgc_code
from public.users u
where u.user_id = s.user_id;

-- D21 sms_messages ----------------------------------------------------------------------------------
-- One row per text. status is the gateway state:
--   queued -> pending (the gateway took it) -> sent -> delivered, or failed; mocked = SMS_MODE=mock.
-- tries = how many 30-minute tries were made (at most 3); next_try_at = when the next one is due.
alter table public.sms_messages
  alter column subscription_id drop not null,
  add column if not exists user_id            uuid references public.users (user_id) on delete cascade,
  add column if not exists phone_number       text,
  add column if not exists purpose            text,
  add column if not exists mode               text check (mode in ('mock', 'local', 'cloud')),
  add column if not exists gateway_message_id text,
  add column if not exists error              text,
  add column if not exists next_try_at        timestamptz,
  add column if not exists created_at         timestamptz not null default now(),
  add column if not exists updated_at         timestamptz not null default now();

alter table public.sms_messages drop constraint if exists sms_messages_status_check;
update public.sms_messages set status = lower(status);
alter table public.sms_messages
  add constraint sms_messages_status_check
  check (status in ('queued', 'pending', 'sent', 'delivered', 'failed', 'mocked'));

create index if not exists sms_messages_gateway_id_idx on public.sms_messages (gateway_message_id);
create index if not exists sms_messages_retry_idx on public.sms_messages (status, next_try_at);

-- sms_messages stays backend-only (no grant to the app), like before.
