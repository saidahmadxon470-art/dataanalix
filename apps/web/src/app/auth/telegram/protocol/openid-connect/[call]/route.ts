import { notFound } from "next/navigation";
import type { NextRequest } from "next/server";

import { apiUrl } from "@/lib/env";

const MAX_BYTES = 4096;

/**
 * Supabase asks here who signed in with a Telegram code (docs/auth.md). The API answers, but it
 * cannot be reached from outside, so its two calls are passed on. Keycloak, whose place our API
 * takes, has them at these addresses. The API checks the caller; nothing is decided here.
 */
async function passOn(request: NextRequest, call: string, expected: string) {
  if (call !== expected) notFound();
  const size = request.headers.get("content-length");
  if (request.body && (size === null || Number(size) > MAX_BYTES)) {
    return new Response(null, { status: 413 });
  }
  const response = await fetch(new URL(`/api/v1/auth/telegram/${call}`, apiUrl()), {
    method: request.method,
    headers: { authorization: request.headers.get("authorization") ?? "" },
    body: request.body ? await request.text() : undefined,
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  }).catch(() => null);
  if (!response) return new Response(null, { status: 503 });
  return Response.json(await response.json(), {
    status: response.status,
    headers: { "Cache-Control": "no-store" },
  });
}

type Context = RouteContext<"/auth/telegram/protocol/openid-connect/[call]">;

export const POST = async (request: NextRequest, { params }: Context) =>
  passOn(request, (await params).call, "token");

export const GET = async (request: NextRequest, { params }: Context) =>
  passOn(request, (await params).call, "userinfo");
