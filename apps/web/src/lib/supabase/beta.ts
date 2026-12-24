import "server-only";

import type { createClient } from "./server";

/** Whether a new account needs an invitation. Unknown (an error) counts as no. */
export async function inviteOnly(supabase: Awaited<ReturnType<typeof createClient>>) {
  const { data } = await supabase.rpc("beta_invite_only");
  return data === true;
}
