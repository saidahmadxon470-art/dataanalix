import { notFound } from "next/navigation";

import { TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getDictionary } from "@/lib/i18n/server";
import type { Workspace } from "@dataanalix/shared-types";

export default async function WorkspacePage({ params }: PageProps<"/workspaces/[id]">) {
  await requireUser();
  const { id } = await params;
  const [t, workspace] = await Promise.all([
    getDictionary(),
    api<Workspace>(`/workspaces/${encodeURIComponent(id)}`),
  ]);
  if (!workspace.ok) {
    // Someone else's workspace looks exactly like one that does not exist.
    if (workspace.status === 404 || workspace.status === 422) notFound();
    return <p role="alert">{t.errors.unavailable}</p>;
  }
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">{workspace.data.name}</h1>
      <p className="text-sm text-zinc-500">
        {t.workspace.created}: {workspace.data.created_at.slice(0, 10)}
      </p>
      <TextLink href="/dashboard">{t.workspace.back}</TextLink>
    </>
  );
}
