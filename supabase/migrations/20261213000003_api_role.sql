-- The database login used by the FastAPI backend.
--
-- It has no privileges of its own (NOINHERIT). Each request switches to `authenticated`
-- and sets the verified user's claims, so row level security applies to the backend too.
-- If the code ever forgot to switch, queries would fail instead of seeing every row.
--
-- No password here. Local development gets one from seed.sql; set a strong one by hand
-- in a hosted project:  alter role dataanalix_api with password '...';

do $$
begin
  if not exists (select 1 from pg_roles where rolname = 'dataanalix_api') then
    create role dataanalix_api login noinherit nobypassrls;
  end if;
end
$$;

grant authenticated to dataanalix_api;
alter role dataanalix_api set statement_timeout = '15s';
alter role dataanalix_api set idle_in_transaction_session_timeout = '30s';
