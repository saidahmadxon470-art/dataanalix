-- Files go from the browser straight to Storage.
--
-- The API asks Storage for an address that takes one file. It works for two hours and cannot be
-- taken back, and Storage asks the policies when the address is made, not when the file arrives:
-- by then it acts as its own administrator. This trigger asks again at that moment. Without it, a
-- file could be sent after its dataset was deleted, where nothing counts or removes it, or be
-- larger than the size that was counted against the owner's quota.

create function private.check_dataset_file() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  v_size bigint;
begin
  -- `uploaded_at` is set when the API starts checking the file: from then on it stays as it is.
  -- The lock makes a deletion of the dataset wait for the file, so that it removes it too.
  select d.size_bytes into v_size from public.datasets d
  where d.storage_path = new.name and d.status = 'uploading' and d.uploaded_at is null
  for share;
  if not found then
    raise exception 'no file is expected here' using errcode = '42501';
  end if;
  -- Storage tries this insert before it takes the file too, and there the size is not known yet.
  if (new.metadata ->> 'size')::bigint <> v_size then
    raise exception 'the file does not have the size that was announced' using errcode = '42501';
  end if;
  return new;
end
$$;

revoke all on function private.check_dataset_file() from public;

create trigger check_dataset_file
  before insert on storage.objects
  for each row when (new.bucket_id = 'datasets')
  execute function private.check_dataset_file();
