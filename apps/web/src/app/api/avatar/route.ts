import { NextResponse } from "next/server";

import { getAccessToken } from "@/lib/auth/session";
import { apiUrl } from "@/lib/env";

const MAX = 1024 * 1024;
const PASS_ON = ["content-type", "cache-control", "x-content-type-options"];

const call = async (token: string, init: RequestInit) =>
  fetch(new URL("/api/v1/me/avatar", apiUrl()), {
    ...init,
    headers: { ...(init.headers as Record<string, string>), Authorization: `Bearer ${token}` },
    cache: "no-store",
    signal: AbortSignal.timeout(30_000),
  }).catch(() => null);

const failure = async (response: Response | null) => {
  const body = await response?.json().catch(() => null);
  return NextResponse.json(
    { code: String(body?.error?.code ?? "service_unavailable") },
    { status: response?.status ?? 503 },
  );
};

/** The signed-in user's own picture. There is no id in the URL: the API uses the token's. */
export async function GET() {
  const token = await getAccessToken(); // sends signed-out visitors to the login page
  const response = await call(token, {});
  if (!response?.ok) return new Response(null, { status: response?.status ?? 503 });
  const headers = new Headers();
  for (const name of PASS_ON) {
    const value = response.headers.get(name);
    if (value) headers.set(name, value);
  }
  return new Response(response.body, { headers });
}

export async function PUT(request: Request) {
  const token = await getAccessToken();
  const declared = Number(request.headers.get("content-length") ?? 0);
  if (declared > MAX) return NextResponse.json({ code: "avatar_too_large" }, { status: 413 });
  const body = await request.arrayBuffer();
  if (body.byteLength > MAX) return NextResponse.json({ code: "avatar_too_large" }, { status: 413 });
  const response = await call(token, {
    method: "PUT",
    body,
    headers: { "Content-Type": request.headers.get("content-type") ?? "" },
  });
  return response?.ok ? new Response(null, { status: 204 }) : failure(response);
}

export async function DELETE() {
  const token = await getAccessToken();
  const response = await call(token, { method: "DELETE" });
  return response?.ok ? new Response(null, { status: 204 }) : failure(response);
}
