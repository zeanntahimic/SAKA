-- English crop description, 9 Dec 2026. Run once in the Supabase SQL Editor.
-- The Lab 12 ERD (D3) has only description_cebuano; English users now see description_english in
-- the "How to grow" card (docs/changes-from-labs.md C33). The existing "select on crops" grant
-- already covers the new column.
alter table public.crops
  add column if not exists description_english text;
