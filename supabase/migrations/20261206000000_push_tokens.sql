-- SAKA: push tokens (UC5, team decision 6 Dec 2026).
-- Each phone that allows notifications gets an Expo push token: its "address" for push notifications.
-- The Lab 12 ERD has no place for it, so this table is added (update the ERD: users 1–many push_tokens).
-- One user can have several phones. Logging out removes that phone's token.
-- Only the backend reads and writes it (the app sends its token through POST /notifications/push-token).

create table public.push_tokens (
  token_id   bigint generated always as identity primary key,
  user_id    uuid not null references public.users (user_id) on delete cascade,
  token      text not null unique,
  created_at timestamptz not null default now()
);

create index push_tokens_user_id on public.push_tokens (user_id);

-- Row Level Security on, with no rules for the app: only the backend (secret key) can use it.
alter table public.push_tokens enable row level security;

grant all on public.push_tokens to service_role;
grant usage, select on sequence public.push_tokens_token_id_seq to service_role;
