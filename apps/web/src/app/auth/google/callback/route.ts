import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { finishGoogle } from "@/lib/auth/google";
import { takeNextPage } from "@/lib/auth/next-page";
import { siteOrigin } from "@/lib/site-origin";
import { createClient } from "@/lib/supabase/server";

/** Where Google sends the visitor back. */
export async function GET(request: NextRequest) {
  const next = await takeNextPage();
  const origin = siteOrigin(request.headers);
  redirect(await finishGoogle(await createClient(), request.nextUrl.searchParams, origin, next));
}
