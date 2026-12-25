import { notFound } from "next/navigation";
import type { NextRequest } from "next/server";

import { passOn } from "@/lib/pass-on";

/**
 * Supabase asks here who signed in with a Telegram code (docs/auth.md). Keycloak, whose place our
 * API takes, has the two calls at these addresses.
 */
async function answer(request: NextRequest, params: Context["params"], expected: string) {
  const { call } = await params;
  if (call !== expected) notFound();
  return passOn(request, `/auth/telegram/${call}`, "authorization", 4096);
}

type Context = RouteContext<"/auth/telegram/protocol/openid-connect/[call]">;

export const POST = (request: NextRequest, { params }: Context) => answer(request, params, "token");

export const GET = (request: NextRequest, { params }: Context) =>
  answer(request, params, "userinfo");
