-- One-time codes for signing in through Telegram (docs/auth.md). They lived in the memory of the
-- API. A site that runs as several short-lived processes needs one place that all of them see.
--
-- Nothing here opens an account by itself: a code works only together with the secret of the
-- browser that asked for it, and of that secret and of the tickets only a hash is kept.

create table private.sign_in_codes (
  -- 'code' is typed by the person; Supabase Auth exchanges the 'grant' and the 'access' ticket.
  kind text not null check (kind in ('code', 'grant', 'access')),
  key text not null check (char_length(key) = 43),  -- a SHA-256 as base64url
  person jsonb not null,  -- id, name and username, as Telegram gives them
  digits text check (digits ~ '^[0-9]{6}$'),
  attempts smallint not null default 0,
  expires_at timestamptz not null,
  primary key (kind, key),
  check ((kind = 'code') = (digits is not null))
);

-- For the login of the API in its own name. The roles it takes on for users cannot see this schema.
grant usage on schema private to dataanalix_api;
grant select, insert, update, delete on private.sign_in_codes to dataanalix_api;
