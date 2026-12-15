"use server";

import { api } from "@/lib/api";
import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import type { AICheck, Page, Workspace } from "@dataanalix/shared-types";

export type AICheckState =
  | { status: "idle" }
  | { status: "ok"; check: AICheck }
  | { status: "error"; error: ErrorKey };

/** One real round trip to the provider. The server picks nothing from the form: the
 * workspace is the user's own newest one, and the API checks the ownership again. */
export async function checkAI(): Promise<AICheckState> {
  await requireUser();
  const spaces = await api<Page<Workspace>>("/workspaces?limit=1");
  if (!spaces.ok) return { status: "error", error: apiErrorKey(spaces.code) };
  const workspace = spaces.data.items[0];
  if (!workspace) return { status: "error", error: "generic" };

  const result = await api<AICheck>("/ai/check", {
    method: "POST",
    body: { workspace_id: workspace.id },
    timeout: 90_000,
  });
  if (!result.ok) return { status: "error", error: apiErrorKey(result.code) };
  return { status: "ok", check: result.data };
}
