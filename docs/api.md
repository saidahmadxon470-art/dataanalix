# API

Base path: `/api/v1`. Outside production, the schema is at `/openapi.json` and the docs at `/docs`.

## GET /api/v1/health

Liveness of the API process.

```json
{ "status": "ok", "service": "dataanalix-api", "version": "0.1.0" }
```

## Web: GET /api/health

Served by Next.js on port 3000. Liveness of the web server; it does not call the API.

```json
{ "status": "ok", "service": "dataanalix-web" }
```
