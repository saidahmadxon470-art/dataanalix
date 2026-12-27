# Limited beta (Phase 28)

**Decision: NOT READY to invite.** The beta features are built and tested locally, but nothing is
deployed: there is no server, domain, hosted database, monitoring or scheduled backup. Google
and Telegram sign-in work on the owner's computer only. No invitation has been sent.
See [Blockers](#blockers).

## What is built

| Area | What |
| --- | --- |
| Access | New accounts by invitation only (a Google email or a Telegram username), with a maximum number, enforced in the database, so calling Supabase Auth directly does not get around it. Off by default |
| First use | A three-step guide on the dashboard until the first dataset exists |
| Help | `/help`: files accepted, the user's own limits, what works, known limitations, data and privacy, contact |
| Feedback | `/feedback`: seven topics including "Report a problem", optional consent to be contacted, at most 20 a day, deleted with the account |
| Measurement | [beta-metrics.sql](../scripts/beta-metrics.sql): counts from rows the product already keeps. No new tracking |

Uzbek, Russian and English. No payments, no subscriptions, no research data collection, no data used for
model training.

## Verified, experimental, unavailable

| Capability | State |
| --- | --- |
| Upload CSV and XLSX, preview, profile, cleaning, analysis, charts, PDF and Excel reports, history, settings, account deletion | Verified **locally** ([testing](testing.md), [production testing](production-testing.md)) |
| Data isolation between users, row level security, private storage, usage limits | Verified locally; not yet on hosted Supabase |
| AI analyst and AI report summaries | **Off.** Quality with a real provider is not validated (Phase 19 and 20 checks outstanding) |
| GPU and ML lab | Experimental, not part of the beta |
| Dashboards of charts, POS or ERP connections, scheduled reports, team sharing | Not available |

## Test results (2026-12-23, local only)

| Check | Result |
| --- | --- |
| API suite | 850 tests. The full run was slowed by the laptop sleeping and had 3 failures and 2 errors: one was the security test that did not yet know the new function, the rest timeouts. All affected files passed when rerun |
| New: invitations, maximum, feedback | 7 passed, including 6 simultaneous sign-ups for 2 places |
| End-to-end: beta, sign-in, language, pages, security | 75 passed and 1 skipped; one sign-in test timed out in that run and the sign-in file then passed 23 of 23 |
| Web | 145 unit tests, typecheck, lint and production build passed |
| Mobile 375 px, Uzbek | Dashboard guide, Help and Feedback without sideways scroll |
| Production containers with these changes | **Not tested:** the API image build hung while downloading packages and was stopped |

One security rule changed: `beta_invite_only()` is the only database function callable without a
session. It returns one boolean for the login page, and the security test names it.

On 2026-12-24 passwords and sign-up were replaced by Google and Telegram. The results after that
change are in [testing](testing.md#sign-in-with-google-and-a-telegram-code).

## Limits

| Setting | Value | Where |
| --- | --- | --- |
| Beta accounts (the operator's own count too) | 10 to start | `private.beta_settings.max_users` |
| File size | 25 MB | `free_beta` plan |
| Uploads | 20 a day, 200 a month; 200 MB a day, 1 GB a month | `free_beta` plan |
| Analyses, reports | 300 and 10 a day; 5,000 and 100 a month | `free_beta` plan |
| Projects, datasets kept | 20, 100 | `free_beta` plan |
| Requests | 600 a minute per user | `API_REQUESTS_PER_MINUTE` |
| AI | `AI_PROVIDER=none`. If ever approved: 30 requests a day per user, 2,000 for everyone | `AI_GLOBAL_DAILY_REQUESTS` |

Ten accounts at 1 GB a month is up to 10 GB of uploads a month. Check this against the Supabase
plan's storage before inviting anyone.

## Operator runbook

Run in the Supabase SQL editor (database owner). Nothing here sends e-mail.

```sql
-- Turn the limited beta on (do this BEFORE the site is public)
update private.beta_settings set invite_only = true, max_users = 10;

-- Invite someone, then write to them yourself. All in lower case: the email of their Google
-- account, or their Telegram username with @
insert into private.beta_invites (invitee) values ('person@gmail.com'), ('@person');

-- Who is invited and who has an account
select i.invitee, u.created_at as joined
from private.beta_invites i
left join auth.users u
  on i.invitee in (
    lower(u.email),
    '@' || lower(u.raw_user_meta_data -> 'custom_claims' ->> 'preferred_username')
  );

-- Stop all new accounts (existing users keep working)
update private.beta_settings set max_users = 0;

-- Read feedback
select created_at, category, may_contact, message, user_id
from public.feedback order by created_at desc;
```

Someone without a Telegram username can be invited only by a Google email. A username can be given
up and taken by someone else, so remove an invitation that is not used.

In the Supabase dashboard keep the **Email provider off**: the app has no passwords, but Supabase
would accept them. Delete users through the app, not the dashboard, or their files stay in Storage.

`SUPPORT_EMAIL` (web) sets the address shown on the login and Help pages.

## Launch steps

| Step | State |
| --- | --- |
| Beta features, documentation | Done locally |
| Choose server, domain, Supabase plan | **Needs your approval** (costs money) |
| Deploy to staging, run smoke test, security probe, 50 MB upload | Blocked by the above |
| Signing in with the real Google and Telegram ([checklist](auth.md#hosted-project-checklist)) | Both work locally. The public address **must be added in your Google account**, and the site needs **a Telegram bot of its own** |
| Scheduled database and Storage backups off the server, one restore | Blocked |
| Uptime and error alerts | Blocked |
| Support address | **Needs your decision** |
| Privacy notice reviewed by someone qualified for the users' country | **Needs your decision** |
| Deploy to production, turn invitation-only on, verify that someone not invited is refused | Blocked; needs approval |
| Send invitations | **Never without your explicit approval** |

## Invitation text

Send from your own mailbox, one person at a time.

> **EN.** You are invited to the DATAANALIX beta. Open (address) and sign in with (Google, as
> person@gmail.com / Telegram, as @person). Upload a sales file (CSV or Excel) and see totals,
> charts and reports. It is a beta: keep your own copy of your files. Tell us what went wrong on
> the Feedback page.

> **UZ.** Sizni DATAANALIX beta sinoviga taklif qilamiz. (manzil) sahifasini ochib, (person@gmail.com
> Google hisobingiz / @person Telegram hisobingiz) orqali kiring. Savdo faylingizni (CSV yoki
> Excel) yuklab, yig‘indilar, grafiklar va hisobotlarni ko‘ring. Bu beta: fayllaringiz nusxasini
> o‘zingizda saqlang. Muammolarni “Fikr bildirish” sahifasida yozing.

## Support and incidents

- Read feedback and the error logs once a day; answer problem reports within two working days.
- Weekly: run the metrics query, check storage use, restore the latest backup once a month.
- Incident: 1) stop new accounts (`max_users = 0`); 2) if data may be exposed, stop the
  containers; 3) keep the logs; 4) roll back ([deployment](deployment.md#rollback)); 5) tell
  affected users what happened and what to do: by e-mail, or on Telegram for accounts without an
  e-mail. Breach-notification duties depend on the country: find out before launch.
- Planned downtime: write to the users a day ahead. A status page is not justified for ten people.

## Success criteria

Measured over four weeks with at least five invited users.

| Measure | Source | Target |
| --- | --- | --- |
| Activation: users with an uploaded dataset | `activated_users / users` | at least 70 % |
| Upload success | `datasets_ready / (ready + failed)`, plus user reports | at least 90 % |
| Analyses and reports that succeed | the `succeeded`/`ready` and `failed` counts | at least 95 % |
| Returned on a second day | `returned_users / users` | at least 40 % |
| Wrong numbers reported and confirmed | feedback, topic accuracy | 0 |
| Uptime | monitoring | at least 99 % |

Uploads refused before a file is saved leave no row; count them from the API logs (4xx on the
uploads route). `analyses` in the query counts recorded runs only.

## When to pause or end

Pause at once: any user sees another's data; data is lost; a confirmed wrong number; a secret
leaks. Pause and fix: uptime under 95 % in a week, or more than one in ten actions fail. End or
rethink: after six weeks fewer than three users return.

## Blockers

1. No staging or production deployment (all Phase 27 external checks are still open).
2. Google and Telegram are set up for the owner's computer only, not for a public address.
3. No scheduled backups: the data-loss window is unlimited.
4. No monitoring or alerts.
5. No support address, and the privacy text has not had a legal review.

**Conditions for READY TO INVITE:** all five closed, the staging checks passed, and your explicit
approval to send the first invitation.
