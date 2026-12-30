import { createClient } from "@/lib/supabase/server";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/** Counts a visit for the owner's admin panel: the browser's random id, and the account if any. */
export async function POST(request: Request) {
  const visitor = (await request.text()).slice(0, 36);
  if (UUID.test(visitor)) {
    // A count that could not be written is not the visitor's problem.
    await (await createClient()).rpc("site_ping", { p_visitor: visitor });
  }
  return new Response(null, { status: 204 });
}
