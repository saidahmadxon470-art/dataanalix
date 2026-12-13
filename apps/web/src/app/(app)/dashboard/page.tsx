import { createWorkspace } from "@/actions/account";
import { ActionForm } from "@/components/action-form";
import { Notice, TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getDictionary } from "@/lib/i18n/server";
import type { Page, Profile, Workspace } from "@dataanalix/shared-types";

export default async function DashboardPage({ searchParams }: PageProps<"/dashboard">) {
  await requireUser();
  const [t, params, profile, workspaces] = await Promise.all([
    getDictionary(),
    searchParams,
    api<Profile>("/me"),
    api<Page<Workspace>>("/workspaces?limit=100"),
  ]);
  const name = profile.ok ? profile.data.full_name : null;

  return (
    <>
      {params.notice === "password-updated" && <Notice>{t.reset.done}</Notice>}
      <h1 className="text-2xl font-semibold tracking-tight">
        {t.dashboard.greeting}
        {name ? `, ${name}` : ""}
      </h1>
      <section className="flex flex-col gap-3">
        <h2 className="font-medium">{t.dashboard.workspaces}</h2>
        {!workspaces.ok ? (
          <p role="alert">{t.errors.unavailable}</p>
        ) : workspaces.data.items.length === 0 ? (
          <p className="text-zinc-500">{t.dashboard.empty}</p>
        ) : (
          <ul className="flex flex-col gap-2">
            {workspaces.data.items.map((workspace) => (
              <li key={workspace.id}>
                <TextLink href={`/workspaces/${workspace.id}`}>{workspace.name}</TextLink>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="max-w-sm">
        <ActionForm
          action={createWorkspace}
          submitLabel={t.dashboard.create}
          fields={[{ name: "name", label: t.fields.workspaceName, maxLength: 120 }]}
        />
      </section>
    </>
  );
}
