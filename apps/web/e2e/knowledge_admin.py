"""Test helper: makes a user a knowledge administrator, or takes it back, and removes what they
wrote.  Usage: knowledge_admin.py add|remove <user id>

The application has no way to do this (by design), so the browser tests use the database
administrator login of the local test stack."""

import sys

from pg8000.native import Connection

URL = ("127.0.0.1", 55322)

action, user = sys.argv[1], sys.argv[2]
db = Connection(user="postgres", password="postgres", host=URL[0], port=URL[1], database="postgres")
if action == "add":
    db.run("insert into public.knowledge_admins (user_id) values (:u) on conflict do nothing", u=user)
else:
    for (entry,) in db.run("select id from public.knowledge_entries where created_by = :u", u=user):
        db.run("delete from public.knowledge_events where entry_id = :e", e=entry)
        db.run("delete from public.knowledge_entries where id = :e", e=entry)
    db.run("delete from public.knowledge_sources where created_by = :u", u=user)
    db.run("delete from public.evaluation_runs where created_by = :u", u=user)
    db.run("delete from public.knowledge_admins where user_id = :u", u=user)
db.close()
