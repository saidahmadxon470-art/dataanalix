-- What the owner set right on the desk of a file: which sheet it is about, and which column is
-- what. Kept with the file, so that the desk, the reports and the assistant all go by it.
-- `{"sheet": 1, "columns": {"1": {"amount": {"at": 4, "name": "Summa"}, "cost": null}}}`

alter table public.datasets add column desk_choice jsonb
  constraint datasets_desk_choice_check
  check (jsonb_typeof(desk_choice) = 'object' and char_length(desk_choice::text) <= 100000);

-- Written by the API, after it has checked that the columns can be used that way.
grant update (desk_choice) on public.datasets to dataanalix_writer;
