# User settings (Phase 22)

One Settings page with five sections: Profile, Preferences, Notifications, Security, Privacy
and data. Everything is about the signed-in user; no route takes another user's id.

## What is where

| Section | What it does | Where it is stored |
| --- | --- | --- |
| Profile | Name, picture. The email is shown when there is one: it comes from Google; Telegram gives none | `profiles.full_name`, `profiles.avatar_updated_at`, private bucket `avatars` |
| Preferences | Language (`en`, `uz`) and theme (`system`, `light`, `dark`) | `profiles.locale`, `profiles.theme` |
| Notifications | Choices for usage notices and product updates | `profiles.notify_usage`, `profiles.notify_product` |
| Security | Sign-in method, last sign-in, sign out of other devices, recent security activity | Supabase Auth; `account_events` |
| Privacy and data | Delete the account and everything it owns | see below |

The language and the theme are saved on the account, so they follow the user to every device.
The server writes `<html lang data-theme>`, so the first paint is already right. Guests (login
page) use a cookie, then the device. Existing code is reused: `/me`, `rememberLocale`, the
`ActionForm` and the same design tokens.

## Notifications: what is real

**No notification is sent by this product yet.** There is no e-mail or push delivery. The
preferences are stored so they can be honoured once a channel exists, and the page says so
above the choices. "Account and security notices" is shown on and cannot be switched off. An
account opened with Telegram has no e-mail, so an e-mail channel could never reach it.

## Theme

Dark is a set of design-token overrides in `globals.css` plus a few text colours. Components
are unchanged. Charts stay on a white panel: their palette was validated against white and
their text colours are fixed, so inverting them would make them unreadable. Checked in a real
browser on the Settings page (desktop and phone width), Usage and Dashboard; other screens
were not visually audited in dark.

## Avatar

PNG, JPEG or WebP, at most 1 MB. The file type is taken from the first bytes, never from the
declared type; SVG (can carry script) is refused. One object per user at `<user id>/avatar` in a
private bucket whose policies allow only that exact name for its owner. It is shown through
`/api/avatar`, which has no id: the API builds the path from the token. Not checked: image
dimensions, or that the bytes after the header are a valid image.

## Security

- There is no password: people sign in with Google or Telegram ([authentication](auth.md)).
- Sessions: Supabase Auth offers no list of a user's sessions to the user, so there is none to
  show. What the page shows is the sign-in method and the last sign-in. **Sign out of other devices** ends every other session (existing refresh tokens stop
  working). Access tokens already issued stay valid until they expire (about an hour).
- `account_events` records: other devices signed out, picture changed or removed, account deleted
  (older accounts may also have "password link requested"). Append-only, no personal data (a
  SHA-256 of the user id), readable only by its owner while the account exists. Signing out other
  devices is reported by the web app itself (it does that with Supabase Auth), so the API accepts
  exactly that one from a client and nothing else.

## Account deletion

Typing the account's own e-mail confirms it, or the word `DELETE` when the account has none. It is
immediate and irreversible; there is no grace period. Signing in again opens a new, empty account.
`POST /api/v1/me/deletion` does, in this order:

1. remove the picture;
2. delete the user's workspaces, which cascades to projects, datasets, charts, analyses,
   conversations, reports and queues every stored file in `file_deletions`;
3. remove those files from Storage (retrying up to 50 rounds of 100);
4. only if nothing is queued and no workspace remains, call `delete_my_account()`, which
   records the event and deletes the auth user (profile, usage and settings cascade). Pressed in
   two places at once, the second waits for the first, finds the account gone and is done too.

If Storage fails, the account stays, the answer is `deletion_incomplete` (503) and pressing the
button again finishes the job, so no file can be left without an owner. Tested with a failing
Storage. The database function refuses (`DL002`, `DL003`) while files or workspaces remain.
What stays: the anonymised `account_events` rows (including `account_deleted`). Knowledge-base
entries written by an administrator are not the user's data and keep a null author.

## Engineering improvements

1. Deletion that cannot orphan files (the order above, the function's guards, a retry path).
2. All settings validated on the server (`extra="forbid"`, strict booleans, literal themes and
   languages) and again by database checks, so the Data API cannot store an invalid value.
3. The theme is applied by the server before the first paint, with no script and no flash.

## Tests

`services/api/tests/integration/test_settings_api.py` (preferences, validation, ownership,
Data API, avatar, events, deletion including the storage-failure path),
`apps/web/tests/settings.test.tsx`, `apps/web/e2e/settings.e2e.ts`.

## Known limitations

- No delivery for notifications; preferences only.
- No list of active sessions (not offered by Supabase Auth).
- Deletion has no grace period and no data export first.
- A deleted user's access token keeps passing signature checks until it expires; the API then
  finds no profile. Other devices are not signed out at the moment of deletion.
- Avatar content is not decoded or resized.
- Dark theme not audited on every screen.
- Not done here and still open from earlier phases: Phase 19 real-provider evaluation, Phase 20
  real-provider AI summary validation, Phase 20 large-file and 1 MiB report boundary tests.
