import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PageHeader, Section } from "@/components/card";
import { ProjectCard } from "@/components/cards";
import { NewProject } from "@/components/new-project";
import { EmptyState, ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { formatDate, isUuid } from "@/lib/format";
import { getDictionary, getLocale } from "@/lib/i18n/server";
import type { Page, Project, Workspace } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getDictionary()).projects.title };
}

export default async function WorkspacePage({ params }: PageProps<"/workspaces/[id]">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const [t, locale, workspace, projects] = await Promise.all([
    getDictionary(),
    getLocale(),
    api<Workspace>(`/workspaces/${id}`),
    api<Page<Project>>(`/workspaces/${id}/projects?limit=100`),
  ]);
  if (!workspace.ok) {
    // Someone else's workspace looks exactly like one that does not exist.
    if (workspace.status === 404) notFound();
    return <ErrorState message={t.errors.unavailable} retry={t.common.retry} />;
  }

  return (
    <>
      <TextLink href="/projects">← {t.projects.title}</TextLink>
      <PageHeader
        title={workspace.data.name}
        description={`${t.workspace.created}: ${formatDate(workspace.data.created_at, locale)}`}
        actions={<NewProject t={t} workspaces={[workspace.data]} workspaceId={workspace.data.id} />}
      />
      <Section title={t.projects.projectsIn}>
        {!projects.ok ? (
          <ErrorState message={t.errors.unavailable} retry={t.common.retry} />
        ) : projects.data.items.length === 0 ? (
          <EmptyState icon="projects" title={t.projects.emptyTitle} body={t.projects.emptyBody} />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {projects.data.items.map((project) => (
              <ProjectCard key={project.id} project={project} t={t} locale={locale} />
            ))}
          </div>
        )}
      </Section>
    </>
  );
}
