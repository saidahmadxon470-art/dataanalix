# API

Base path `/api/v1`. Outside production: schema at `/openapi.json`, docs at `/docs`.
TypeScript types: `@dataanalix/shared-types`.

## Authentication

Every endpoint except health needs `Authorization: Bearer <Supabase access token>`.

## Endpoints

| Method and path | Result |
| --- | --- |
| GET `/health` | liveness |
| GET `/health/ready` | database reachable, else 503 |
| GET, PATCH `/me` | the signed-in user's profile; `full_name` and `locale` (`uz`, `en`) can change |
| GET `/overview` | how many workspaces, projects, datasets and analysis runs the user has |
| GET `/projects`, `/datasets`, `/analysis-runs` | lists across all of the user's workspaces |
| POST, GET `/workspaces` | create, list |
| GET, PATCH, DELETE `/workspaces/{id}` | one workspace |
| POST, GET `/workspaces/{id}/projects` | create, list |
| GET, PATCH, DELETE `/projects/{id}` | one project |
| POST, GET `/projects/{id}/datasets` | create metadata, list |
| GET, PATCH, DELETE `/datasets/{id}` | one dataset |
| GET `/datasets/{id}/analysis-runs` | history |
| GET `/analysis-runs/{id}` | one run |

Lists take `limit` (1-100, default 20) and `offset`, newest first, and return
`{"items": [], "limit": 20, "offset": 0}`. Create returns 201, delete 204.

## Errors

```json
{ "error": { "code": "not_found", "message": "Resource not found." } }
```

401 `unauthorized`, 404 `not_found` (also for other users' records), 409 `conflict`,
422 `validation_error` or `invalid_value`, 503 `service_unavailable`.
Unknown request fields are refused.

## Web: GET /api/health

Served by Next.js on port 3000. Liveness of the web server only.

## Contract for the analytics worker (later phase)

A run is a row in `analysis_runs`. The worker takes `queued` rows, sets `running`, calls an
`analysis-engine` operation and stores its `OperationResult`: `operation`, `version` to
`operation_version`, `values` to `result`, `warnings` to `warnings`; then `succeeded` or
`failed` with `error_message`. Creating runs through the API is added together with the worker.
