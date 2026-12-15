-- A result whose run could not be saved to the history has no run to point at: it is still
-- recorded (as unverified), with no run_id.
alter table public.result_verifications drop constraint if exists result_verifications_check;
alter table public.result_verifications
  add constraint result_verifications_subject_run check (subject = 'run' or run_id is null);
