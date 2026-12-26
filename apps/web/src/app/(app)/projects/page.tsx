import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/card";
import { ProjectList } from "@/components/cards";
import { ListFilters, Pager } from "@/components/list-tools";
import { NewProject } from "@/components/new-project";
import { EmptyState, ErrorState } from "@/components/states";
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
  const active = q !== "" || sort !== "activity";

  return (
    <>
      <PageHeader
        title={t("projects.title")}
        description={t("projects.intro")}
        actions={<NewProject workspaces={workspaces.ok ? workspaces.data.items : []} />}
      />
      {!projects.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : (
        <>
          {(active || (projects.data.total ?? 0) > PAGE_SIZE) && (
            <ListFilters
              action="/projects"
              q={q}
              placeholder={t("projects.searchPlaceholder")}
              active={active}
              selects={[
                {
                  name: "sort",
                  label: t("workspace.sortBy"),
                  value: sort,
                  options: SORTS.map((value) => ({ value, label: t(`projects.sort.${value}`) })),
                },
              ]}
            />
          )}
          {projects.data.items.length > 0 ? (
            <ProjectList projects={projects.data.items} />
          ) : q ? (
            <EmptyState
              icon="projects"
              title={t("workspace.noMatchTitle")}
              body={t("workspace.noMatchBody")}
            />
          ) : (
            <EmptyState
              icon="projects"
              title={t("projects.emptyTitle")}
              body={t("projects.emptyBody")}
            />
          )}
          <Pager
            total={projects.data.total ?? projects.data.items.length}
            offset={offset}
            shown={projects.data.items.length}
            limit={PAGE_SIZE}
            href={(next) => `/projects${query({ q, sort, offset: next })}`}
          />
        </>
      )}
    </>
  );
}
