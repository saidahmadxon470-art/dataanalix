import "server-only";

import { apiUrl } from "@/lib/env";

/** The body as text, or null if it is longer than `most` bytes. */
async function smallBody(request: Request, most: number): Promise<string | null> {
  const reader = request.body?.getReader();
  const parts: Uint8Array[] = [];
  let size = 0;
  while (reader) {
    const { done, value } = await reader.read();
    if (done) break;
    size += value.length;
    if (size > most) {
      await reader.cancel();
      return null;
    }
    parts.push(value);
  }
  return Buffer.concat(parts).toString();
}

/**
 * Passes a call of another service on to the API, which cannot be reached from outside. The API
 * checks the caller by the header named here (`proof`); nothing is decided here.
 */
export async function passOn(request: Request, path: string, proof: string, most: number) {
  const body = await smallBody(request, most);
  if (body === null) return new Response(null, { status: 413 });
  const headers = new Headers();
  for (const name of [proof, "content-type"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const response = await fetch(new URL(`/api/v1${path}`, apiUrl()), {
    method: request.method,
    headers,
    body: body || undefined,
    cache: "no-store",
    signal: AbortSignal.timeout(20_000),
  }).catch(() => null);
  if (!response) return new Response(null, { status: 503 });
  return Response.json(await response.json(), {
    status: response.status,
    headers: { "Cache-Control": "no-store" },
  });
}
