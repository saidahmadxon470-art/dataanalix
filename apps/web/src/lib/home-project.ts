import "server-only";

import { getTranslations } from "next-intl/server";

import { api, type ApiResult } from "@/lib/api";
import { isUuid } from "@/lib/format";
import type { Page, Project, Workspace } from "@dataanalix/shared-types";

/** The chosen workspace, else the newest one, else a first one made now. */
export async function workspaceFor(chosen: string): Promise<ApiResult<string>> {
  if (isUuid(chosen)) return { ok: true, data: chosen };
  const existing = await api<Page<Workspace>>("/workspaces?limit=1");
  if (!existing.ok) return existing;
  if (existing.data.items[0]) return { ok: true, data: existing.data.items[0].id };
  // Named in the user's language; from then on it is their own content.
  const t = await getTranslations("projects");
  const created = await api<Workspace>("/workspaces", {
    method: "POST",
    body: { name: t("defaultWorkspace") },
  });
  return created.ok ? { ok: true, data: created.data.id } : created;
}

/**
 * Where a file goes when nobody chose a folder: the newest one, or a first one made now. An owner
 * with one shop never has to know that folders exist.
 */
export async function projectFor(chosen: string): Promise<ApiResult<string>> {
  if (isUuid(chosen)) return { ok: true, data: chosen };
  const existing = await api<Page<Project>>("/projects?limit=1");
  if (!existing.ok) return existing;
  if (existing.data.items[0]) return { ok: true, data: existing.data.items[0].id };
  const workspace = await workspaceFor("");
  if (!workspace.ok) return workspace;
  const t = await getTranslations("projects");
  const created = await api<Project>(`/workspaces/${workspace.data}/projects`, {
    method: "POST",
    body: { name: t("defaultProject"), description: null },
  });
  return created.ok ? { ok: true, data: created.data.id } : created;
}
