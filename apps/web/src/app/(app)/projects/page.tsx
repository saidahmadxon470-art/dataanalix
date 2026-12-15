import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { createWorkspace } from "@/actions/account";
import { ActionForm } from "@/components/action-form";
import { Card, PageHeader, Section } from "@/components/card";
import { ProjectCard } from "@/components/cards";
import { ListFilters, Pager } from "@/components/list-tools";
import { NewProject } from "@/components/new-project";
import { EmptyState, ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getWorkspaces } from "@/lib/data";
import { PAGE_SIZE, choice, offsetOf, one, query } from "@/lib/list-query";
import type { Page, Project } from "@dataanalix/shared-types";

const SORTS = ["activity", "name", "created"] as const;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("projects"))("title") };
}

export default async function ProjectsPage({ searchParams }: PageProps<"/projects">) {
  await requireUser();
  const raw = await searchParams;
  const q = one(raw, "q").trim().slice(0, 100);
  const sort = choice(raw, "sort", SORTS);
  const offset = offsetOf(raw);
  const [t, projects, workspaces] = await Promise.all([
    getTranslations(),
    api<Page<Project>>(
      `/projects${query({ limit: PAGE_SIZE, offset, q, sort, desc: sort === "name" ? "false" : "true" })}`,
    ),
    getWorkspaces(),
  ]);
  const spaces = workspaces.ok ? workspaces.data.items : [];
  const filtered = q !== "";

  return (
    <>
      <PageHeader
        title={t("projects.title")}
        description={t("projects.intro")}
        actions={<NewProject workspaces={spaces} />}
      />
      <ListFilters
        action="/projects"
        q={q}
        placeholder={t("projects.searchPlaceholder")}
        active={filtered || sort !== "activity"}
        selects={[
          {
            name: "sort",
            label: t("workspace.sortBy"),
            value: sort,
            options: SORTS.map((value) => ({ value, label: t(`projects.sort.${value}`) })),
          },
        ]}
      />
      {!projects.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : projects.data.items.length === 0 ? (
        filtered ? (
          <EmptyState
            icon="projects"
            title={t("workspace.noMatchTitle")}
            body={t("workspace.noMatchBody")}
          />
        ) : (
          <EmptyState icon="projects" title={t("projects.emptyTitle")} body={t("projects.emptyBody")} />
        )
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {projects.data.items.map((project) => (
              <ProjectCard key={project.id} project={project} />
            ))}
          </div>
          <Pager
            total={projects.data.total ?? projects.data.items.length}
            offset={offset}
            shown={projects.data.items.length}
            limit={PAGE_SIZE}
            href={(next) => `/projects${query({ q, sort, offset: next })}`}
          />
        </>
      )}

      <Section title={t("projects.workspaces")}>
        <p className="text-sm text-muted">{t("projects.workspacesNote")}</p>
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
            submitLabel={t("projects.createWorkspace")}
            fields={[{ name: "workspaceName", label: t("fields.workspaceName"), maxLength: 120 }]}
          />
        </Card>
      </Section>
    </>
  );
}
