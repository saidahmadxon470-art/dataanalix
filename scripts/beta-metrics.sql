-- Beta product metrics, computed from rows the product already keeps. No new tracking, no file
-- contents, no names or e-mail addresses: only counts. Run it as the database owner (Supabase
-- SQL editor, or psql). See docs/beta.md for what each number means and its target.
with users as (
  select id, created_at from auth.users
),
-- Every day (UTC) on which a user did something that leaves a row.
activity as (
  select w.owner_id as user_id, d.created_at
  from public.datasets d join public.workspaces w on w.id = d.workspace_id
  union all
  select w.owner_id, a.created_at
  from public.analysis_runs a join public.workspaces w on w.id = a.workspace_id
  union all
  select owner_id, created_at from public.reports
),
active_days as (
  select user_id, count(distinct (created_at at time zone 'utc')::date) as days
  from activity group by user_id
)
select
  (select count(*) from users) as users,
  (select count(distinct w.owner_id)
     from public.datasets d join public.workspaces w on w.id = d.workspace_id) as activated_users,
  (select count(*) from public.datasets where status = 'ready') as datasets_ready,
  (select count(*) from public.datasets where status = 'failed') as datasets_failed,
  (select count(*) from public.analysis_runs where status = 'succeeded') as analyses_succeeded,
  (select count(*) from public.analysis_runs where status = 'failed') as analyses_failed,
  (select count(*) from public.reports where status = 'ready') as reports_ready,
  (select count(*) from public.reports where status = 'failed') as reports_failed,
  (select count(*) from active_days where days >= 2) as returned_users,
  (select count(*) from public.feedback) as feedback_messages,
  (select count(*) from public.feedback where category = 'problem') as problem_reports;
