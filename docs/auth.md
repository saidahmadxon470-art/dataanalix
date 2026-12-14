# Authentication

Supabase Auth with email and password. No social login.

## Where it runs

All auth calls are made by the Next.js server (Server Actions, Server Components and
`src/proxy.ts`). There is no Supabase client in the browser and no `NEXT_PUBLIC_` variable.

## Flows

| Flow | What happens |
| --- | --- |
| Sign up | `signUp` with name and language, then "check your email". An existing address gets the same answer. |
| Confirm email | The link opens `/auth/confirm`. Only pressing the button uses the one-time token, so mail scanners that open links do not spend it. |
| Log in | Then the profile's language is applied and the user returns to the page they asked for (same site only). Emails follow the language of the account ([i18n.md](i18n.md)). |
| Log out | Ends the session on this device. |
| Forgot password | Same answer whether or not the account exists. |
| Reset password | The link gives a session and a 15-minute signed ticket bound to it. Without the ticket the form and its action refuse. Afterwards all other sessions are ended. |

## Session

- Cookies `dataanalix-auth*`: `httpOnly`, `SameSite=Lax`, `Secure` in production.
- `src/proxy.ts` refreshes an expiring session and redirects early. It is not the protection:
  every protected page and action checks the user again, the API verifies the token, and row
  level security checks ownership in the database.
- Identity comes from `getClaims()`, which verifies the token's signature.
- A session that can no longer be refreshed lands on `/login` with "your session has ended".

## Protected pages

`/dashboard`, `/projects`, `/datasets`, `/analyst`, `/history`, `/settings`, `/workspaces/*` and
`/reset-password` need a session.
`/login`, `/signup`, `/forgot-password`, `/verify-email` redirect signed-in users away.

## Limits to know

- After logout or a password reset, an access token already issued stays valid for the API
  until it expires (1 hour). Sessions cannot be refreshed any more.
- Supabase sees the web server's address, so its per-IP limits are shared by all users.
  Before going public, add CAPTCHA (needs code here and a setting in Supabase) and rate
  limiting at the edge.
- The raised limits in `supabase/config.jsonc` are for local testing only.
- The reset ticket protects this app. Supabase's own API is protected by
  `require_current_password`, which must also be on in a hosted project.

## Hosted project checklist

Nothing has been set up on a hosted project. Do not use `supabase config push`: the file holds
localhost addresses and local test limits. In the dashboard:

1. Apply the migrations in order.
2. Authentication > URL Configuration: set Site URL to the web app's `https://` address.
3. Email provider: on, "Confirm email" on, minimum password length 8, "Secure password
   change" on, require the current password on. Anonymous sign-ins off.
4. JWT signing keys: asymmetric (ES256 or RS256). The API rejects HS256.
5. Email templates: paste `supabase/templates/*.html` with their subjects. Without this the
   links do not reach `/auth/confirm` and confirmation does not work.
6. Custom SMTP. The built-in mail service is for trying out only.
7. Web server variables: `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `API_URL`,
   `AUTH_COOKIE_SECRET` (new random value, 32+ characters). No secret/service_role key.
