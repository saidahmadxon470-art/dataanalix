# Authentication

People sign in with **Google** or with a **code from a Telegram bot**, through Supabase Auth. There
is no password, no sign-up form and no email from us: the account is created at the first sign-in.

## Where it runs

All auth calls are made by the Next.js server (route handlers, Server Components and
`src/proxy.ts`). There is no Supabase client in the browser and no `NEXT_PUBLIC_` variable.

## Signing in with Google

1. The login page links to `/auth/google`. It asks Supabase for Google's address and sends the
   browser there, leaving two short-lived cookies: a one-time key (PKCE) and the page to open
   afterwards.
2. Google confirms the person and returns them to Supabase (`/auth/v1/callback`), which sends them
   on to `/auth/callback` with a one-time code.
3. `/auth/callback` exchanges the code and the key for a session. The code is useless in any other
   browser. A new account takes the language of the browser; an older one brings its own.

## Signing in with a Telegram code

1. The login page links to `/auth/telegram`. It gives the browser a random secret (cookie
   `dataanalix-telegram`, 30 minutes) and opens `/login/telegram`.
2. That page shows a link to our bot, and the same link as a QR code for people whose Telegram is
   on their phone. The link carries the SHA-256 of the secret, never the secret.
3. The person presses **Start**, and the bot answers with a 6-digit code.
4. The person types the code on the page. The API accepts it only with the secret of that browser
   and returns a grant.
5. The web server takes the grant to Supabase Auth, which asks the API whose it is and opens the
   session. The visitor stays on our page all the time.

| Rule | Value |
| --- | --- |
| A code works | for 5 minutes, once, in the browser that asked for it |
| Wrong attempts | after 5 a new code is needed |
| A new code | replaces the earlier one of that browser |
| The bot answers | at most 5 times a minute to one person, in private chats only |
| A grant works | for 1 minute, once |
| Kept | in the database until used or expired ([where](database.md#sign-in-codes)), so any process of the API can check it |

Supabase has no sign-in with a Telegram code, so our API takes the place of a **Keycloak** server,
a sign-in service that people run themselves. Supabase calls
`/auth/telegram/protocol/openid-connect/token` and `…/userinfo` on the web server, which passes
them on to the API. They answer only a caller that knows `TELEGRAM_LOGIN_SECRET` and holds a grant.
In the database these accounts have the provider `keycloak`. Supabase's "custom providers" refuse
plain http and private addresses (tried on 2026-12-24), so they cannot be used on your computer.

### How messages reach the bot

| | The bot asks for them | Telegram brings them |
| --- | --- | --- |
| Chosen by | no `TELEGRAM_WEBHOOK_URL` | `TELEGRAM_WEBHOOK_URL=https://<site>/auth/telegram/updates` |
| Suits | your computer, one server | Vercel, or more than one API process |
| Needs | one API process that never stops | an address Telegram can reach |

In the second way the first visitor of each API process who opens the page for a code makes sure that
Telegram has the address. Telegram shows a secret made from the bot token with every message, so
nobody else can bring one. While Telegram has an address it gives nothing to those who ask: the
button on a computer that shares the bot stops working. To go back to asking, remove the address with
Telegram's `deleteWebhook`.

## When it does not work out

The login page says why (`/login?problem=…`) and still remembers the page to open next. A wrong or
expired code is explained on the page for the code.

| `problem` | When |
| --- | --- |
| `cancelled` | The person pressed cancel at Google |
| `notSetUp` | Supabase does not know this way of signing in, or the API has no bot token (see below) |
| `invitation` | The [limited beta](beta.md) is on and the account is not invited, or it is full |
| `closed` | New accounts are switched off in Supabase |
| `unavailable` | Supabase, the API or Telegram does not answer |
| `failed` | Anything else: cookies are blocked, or the page for the code was open for over 30 minutes |

## Accounts

- **Google** gives a confirmed email and a name. If an account with the same email exists (even
  one opened with a password earlier), Supabase continues that account and its data.
- **Telegram** gives a name and often a username, never an email. It is therefore a separate
  account: someone who uses both buttons has two. Joining them is not built (see
  [DECISIONS](DECISIONS.md)).
- Both are matched by the number Google or Telegram gave the person, which never changes, not by
  the name or username.
- The name only fills in the profile and can be changed. Nobody gets access through it.
- Anyone who controls the Google or Telegram account controls the account here. Two-step
  verification is a setting of Google and Telegram, not ours.

## Session

- Cookies `dataanalix-auth*`, `dataanalix-next` and `dataanalix-telegram`: `httpOnly`,
  `SameSite=Lax`, `Secure` in production.
- `src/proxy.ts` refreshes an expiring session and redirects early. It is not the protection:
  every protected page and action checks the user again, the API verifies the token, and row
  level security checks ownership in the database.
- Identity comes from `getClaims()`, which verifies the token's signature.
- A session that can no longer be refreshed lands on `/login` with "your session has ended".
- Logging out ends the session on this device; Settings can end the others.

`/dashboard`, `/projects`, `/datasets`, `/charts`, `/analyst`, `/history`, `/settings`, `/help`,
`/feedback` and `/workspaces/*` need a session. `/login` and `/login/telegram` send signed-in users
to the dashboard.

## Setting it up on your machine

Until the keys are in `.env`, the login page answers "not set up yet". The keys are secrets: they
stay in `.env` (never committed). `npm run db:start` prints which of the two is ready, never a value.

### Google

In the [Google Auth Platform](https://console.cloud.google.com/auth/overview), in a project of
your own ([Supabase's guide](https://supabase.com/docs/guides/auth/social-login/auth-google)):

1. Get started: app name, your email, audience **External**.
2. Audience: leave the status on *Testing*. The app asks only for the name and email, and for that
   Google needs no list of test users ([Google](https://support.google.com/cloud/answer/15549945)).
3. Clients > Create client > **Web application**. Authorized redirect URI:
   `http://127.0.0.1:55321/auth/v1/callback`
4. Copy the client ID and client secret to `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.
5. Google's keys are read when the stack starts, so restart it (your data stays):

```powershell
npm run db:stop
```

```powershell
npm run db:start
```

### Telegram

1. In [@BotFather](https://t.me/BotFather) create a bot with `/newbot`. People see its name and
   picture. Use it for nothing else, and one bot per installation: Telegram gives a bot's messages
   to one program at a time, so your computer and a server cannot share one.
2. Copy its token to `TELEGRAM_BOT_TOKEN` and restart the API. Whoever has the token can write to
   people as the bot; if it gets out, revoke it in BotFather.
3. Leave `TELEGRAM_LOGIN_SECRET` as it is in `.env.example`: the local Supabase has the same sample
   value (`supabase/config.jsonc`). It works on your computer only; production refuses it.

The API's log then says `Telegram: @your_bot sends the sign-in codes`. The local Supabase reaches
the web app at `http://host.docker.internal:3000`, so it has to run on port 3000.

To try it without Telegram, use the [stand-in](testing.md#the-suites).

## Hosted project checklist

The hosted project exists since 2026-12-24, and nothing is set up in it yet. Do not use `supabase
config push`: the file holds localhost addresses and local test limits. In the dashboard:

1. Apply the migrations in order.
2. Authentication > URL Configuration: Site URL = the web app's `https://` address; Redirect URLs
   = exactly `https://<domain>/auth/callback`. With a wrong value people end on the home page
   without a session.
3. Providers > **Email: off**. This is what stops passwords and emailed links; the app has no
   page for them, but Supabase itself would accept them. Anonymous sign-ins off, Phone off.
4. Providers > **Google**: on, with its own client ID and secret. In Google, the redirect URI is
   `https://<project-ref>.supabase.co/auth/v1/callback`. Publish the app (Audience) before real
   users come; Google shows its name and logo to everyone only after verifying them
   ([Google](https://support.google.com/cloud/answer/10311615)).
5. Providers > **Keycloak**: on, for the Telegram codes. Client ID `dataanalix`; secret = your own
   `TELEGRAM_LOGIN_SECRET`; Realm URL `https://<domain>/auth/telegram`. Sign-in **without an email
   must be allowed**: `external_keycloak_email_optional` in
   [Supabase's management API](https://api.supabase.com/api/v1-json). How the dashboard names it was
   not checked. Without it the page ends with "signing in did not finish".
6. JWT signing keys: asymmetric (ES256 or RS256). The API rejects HS256.
7. Web server variables: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `API_URL`. No
   secret/service_role key, and no Google or Telegram key.
8. API variables: `TELEGRAM_BOT_TOKEN` of a bot made for this site, `TELEGRAM_LOGIN_SECRET`
   (for example from `openssl rand -base64 32`) and, on Vercel, `TELEGRAM_WEBHOOK_URL`
   ([why](#how-messages-reach-the-bot)).
9. `node scripts/smoke-test.mjs https://<domain>` fails until Google answers and the page for the
   code shows the bot. It cannot see whether step 5 is complete: sign in once with a code.

## Limits to know

- After logout an access token already issued stays valid for the API until it expires (1 hour).
  The session cannot be refreshed any more.
- Supabase sees the web server's address, so its per-IP limits (sign-ins, token refreshes) are
  shared by all users: raise them in Authentication > Rate Limits before many people use the app.
- The raised limits in `supabase/config.jsonc` are for local testing only.
- If Google or Telegram is down, its users cannot sign in; sessions that exist keep working.
- A code opens the account of whoever pressed Start. Someone who is talked into passing it on gives
  the account away; the bot says so with every code ([security](security.md#codes-from-the-telegram-bot)).
