import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { takeNextPage } from "@/lib/auth/next-page";
import { finishSignIn } from "@/lib/auth/sign-in";
import { createClient } from "@/lib/supabase/server";

/** Where Supabase sends the visitor back after Google. */
export async function GET(request: NextRequest) {
  const next = await takeNextPage();
  redirect(await finishSignIn(await createClient(), request.nextUrl.searchParams, next));
}
