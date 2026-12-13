/**
 * Types shared with the frontend. `api.d.ts` is generated from the API's OpenAPI schema,
 * so change the Pydantic models and run `npm run generate:types` instead of editing it.
 */
import type { components } from "./api";

export type HealthResponse = components["schemas"]["HealthResponse"];
