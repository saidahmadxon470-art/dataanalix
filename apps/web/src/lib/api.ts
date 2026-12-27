import "server-only"; // the access token is attached here and must never reach the browser

import { getAccessToken } from "@/lib/auth/session";
import { apiUrl } from "@/lib/env";

export type ApiResult<T> = { ok: true; data: T } | { ok: false; status: number; code: string };

type Options = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  /** Of someone else than the signed-in user; null while nobody has signed in yet. */
  token?: string | null;
  /** Milliseconds. An API that was asleep needs some seconds to start. */
  timeout?: number;
};

/** Calls the FastAPI backend as the signed-in user. The API decides whose data that is. */
export async function api<T>(path: string, options: Options = {}): Promise<ApiResult<T>> {
  const token = options.token === undefined ? await getAccessToken() : options.token;
  try {
    const response = await fetch(new URL(`/api/v1${path}`, apiUrl()), {
      method: options.method ?? "GET",
      headers: {
        ...(token && { Authorization: `Bearer ${token}` }),
        "Content-Type": "application/json",
      },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      cache: "no-store",
      signal: AbortSignal.timeout(options.timeout ?? 20_000),
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      return { ok: false, status: response.status, code: String(body?.error?.code ?? "") };
    }
    const data = response.status === 204 ? null : await response.json();
    return { ok: true, data: data as T };
  } catch {
    return { ok: false, status: 503, code: "service_unavailable" };
  }
}
