-- The API records a file's size once it has read it. Same role, same row level security;
-- users still cannot write these columns themselves.
grant update (row_count, column_count, column_names) on public.datasets to dataanalix_writer;
