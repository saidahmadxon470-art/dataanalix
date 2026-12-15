-- Deleting a conversation sets message_id to null on its verifications (the foreign key's
-- own update). That is the only change a verification record may ever undergo.
create or replace function public.result_verifications_immutable() returns trigger
  language plpgsql
as $$
begin
  if old.message_id is not null and new.message_id is null
     and (to_jsonb(new) - 'message_id') = (to_jsonb(old) - 'message_id') then
    return new;
  end if;
  raise exception 'result verifications cannot be changed' using errcode = 'insufficient_privilege';
end;
$$;
