-- A file can be made from several others of the same owner: months put one under another, or a
-- price list joined to the sales. It is an ordinary dataset with its own file and stays when one
-- of them is deleted, so what it was made from is kept as text:
-- `[{"id": "…", "name": "Oktabr"}]`. Only the API's writer role can say this.
alter table public.datasets add column combined_from jsonb
  constraint datasets_combined_from_check
  check (jsonb_typeof(combined_from) = 'array' and char_length(combined_from::text) <= 20000);

grant insert (combined_from) on public.datasets to dataanalix_writer;

-- What the owner wrote about certain days, because no file tells it: repairs, a sale, a new shop
-- next door. `[{"first": "2026-12-01", "last": "2026-12-10", "text": "Ta'mirlash"}]`
alter table public.datasets add column day_notes jsonb
  constraint datasets_day_notes_check
  check (jsonb_typeof(day_notes) = 'array' and char_length(day_notes::text) <= 30000);

grant update (day_notes) on public.datasets to dataanalix_writer;
