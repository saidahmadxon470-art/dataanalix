import type { Metadata } from "next";

import { createWorkspace } from "@/actions/account";
import { ActionForm } from "@/components/action-form";
import { Card, PageHeader, Section } from "@/components/card";
import { ProjectCard } from "@/components/cards";
import { NewProject } from "@/components/new-project";
import { EmptyState, ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { requireUser } from "@/lib/auth/session";
import { getProjects, getWorkspaces } from "@/lib/data";
import { getDictionary, getLocale } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getDictionary()).projects.title };
}

export default async function ProjectsPage() {
  await requireUser();
  const [t, locale, projects, workspaces] = await Promise.all([
    getDictionary(),
    getLocale(),
    getProjects(),
    getWorkspaces(),
  ]);
  const spaces = workspaces.ok ? workspaces.data.items : [];

  return (
    <>
      <PageHeader
        title={t.projects.title}
        description={t.projects.intro}
        actions={<NewProject t={t} workspaces={spaces} />}
      />
      {!projects.ok ? (
        <ErrorState message={t.errors.unavailable} retry={t.common.retry} />
      ) : projects.data.items.length === 0 ? (
        <EmptyState icon="projects" title={t.projects.emptyTitle} body={t.projects.emptyBody} />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {projects.data.items.map((project) => (
            <ProjectCard key={project.id} project={project} t={t} locale={locale} />
          ))}
        </div>
      )}

      <Section title={t.projects.workspaces}>
        <p className="text-sm text-muted">{t.projects.workspacesNote}</p>
        <Card className="flex max-w-md flex-col gap-4">
          {spaces.length > 0 && (
            <ul className="flex flex-col gap-2 text-sm">
              {spaces.map((workspace) => (
                <li key={workspace.id}>
                  <TextLink href={`/workspaces/${workspace.id}`}>{workspace.name}</TextLink>
                </li>
              ))}
            </ul>
          )}
          <ActionForm
            action={createWorkspace}
            variant="secondary"
            submitLabel={t.projects.createWorkspace}
            fields={[{ name: "workspaceName", label: t.fields.workspaceName, maxLength: 120 }]}
          />
        </Card>
      </Section>
    </>
  );
}
