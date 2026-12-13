-- LOCAL DEVELOPMENT ONLY. Runs after migrations on the local stack and is never pushed
-- to a hosted project (unless someone passes --include-seed: do not).
alter role dataanalix_api with password 'local-dev-only';
