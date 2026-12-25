import "server-only"; // API_URL must never reach the browser bundle

import type { HealthResponse } from "@dataanalix/shared-types";

export type ApiHealth =
  | { reachable: true; version: string }
  | { reachable: false; reason: "unexpected" | "unreachable" }
  | { reachable: false; reason: "http"; status: number };

const DEFAULT_API_URL = "http://127.0.0.1:8000";
const TIMEOUT_MS = 20_000; // one that was asleep needs some seconds to start

export async function getApiHealth(): Promise<ApiHealth> {
  const baseUrl = process.env.API_URL || DEFAULT_API_URL;

  try {
    const response = await fetch(new URL("/api/v1/health", baseUrl), {
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    if (!response.ok) {
      return { reachable: false, reason: "http", status: response.status };
    }

    const body = (await response.json()) as Partial<HealthResponse>;
    if (body.status !== "ok" || typeof body.version !== "string") {
      return { reachable: false, reason: "unexpected" };
    }
    return { reachable: true, version: body.version };
  } catch {
    // The underlying error can contain internal host names, so it is not shown.
    return { reachable: false, reason: "unreachable" };
  }
}
