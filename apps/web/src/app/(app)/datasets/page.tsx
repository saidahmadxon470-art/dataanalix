import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { Card, PageHeader, Section } from "@/components/card";
import { FileList } from "@/components/cards";
import { ListFilters, Pager } from "@/components/list-tools";
import { EmptyState, ErrorState } from "@/components/states";
import { Fold } from "@/components/ui";
import { Icon } from "@/components/icons";
import { UploadPanel } from "@/components/upload-panel";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getProjects } from "@/lib/data";
import { PAGE_SIZE, choice, offsetOf, one, query } from "@/lib/list-query";
import type { Dataset, Page } from "@dataanalix/shared-types";

const SORTS = ["created", "name", "size"] as const;
const KINDS = ["all", "original", "cleaned"] as const;
const STATUSES = ["all", "ready", "uploading", "pending", "failed"] as const;
/** A short list needs no search. */
const FEW = 5;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("datasets"))("title") };
}

export default async function DatasetsPage({ searchParams }: PageProps<"/datasets">) {
  await requireUser();
  const raw = await searchParams;
  const q = one(raw, "q").trim().slice(0, 100);
  const sort = choice(raw, "sort", SORTS);
  const kind = choice(raw, "kind", KINDS);
  const status = choice(raw, "status", STATUSES);
  const offset = offsetOf(raw);
  const [t, datasets, projects] = await Promise.all([
    getTranslations(),
    api<Page<Dataset>>(
      `/datasets${query({
        limit: PAGE_SIZE,
        offset,
        q,
        sort,
        desc: sort === "name" ? "false" : "true",
        kind: kind === "all" ? "" : kind,
        status: status === "all" ? "" : status,
      })}`,
    ),
    getProjects(),
  ]);
  const filtered = q !== "" || kind !== "all" || status !== "all";
  const active = filtered || sort !== "created";

  return (
    <>
      <PageHeader title={t("datasets.title")} description={t("datasets.intro")} />
      <Card>
        {projects.ok ? (
          <UploadPanel projects={projects.data.items} open="file" />
        ) : (
          <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
        )}
      </Card>
      {!datasets.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : datasets.data.items.length === 0 && !filtered ? (
        <EmptyState icon="table" title={t("datasets.emptyTitle")} body={t("datasets.emptyBody")} />
      ) : (
        <Section
          title={t("datasets.yours")}
          action={
            (datasets.data.total ?? 0) > 1 && (
              <Link href="/datasets/combine" className={buttonClass("secondary")}>
                <Icon name="copy" className="size-5" />
                {t("datasets.combine")}
              </Link>
            )
          }
        >
          {(active || (datasets.data.total ?? 0) > FEW) && (
            <Fold label={t("datasets.filters")} open={active}>
              <ListFilters
                action="/datasets"
                q={q}
                placeholder={t("datasets.searchPlaceholder")}
                active={active}
                selects={[
                  {
                    name: "kind",
                    label: t("datasets.kindLabel"),
                    value: kind,
                    options: KINDS.map((value) => ({ value, label: t(`datasets.kind.${value}`) })),
                  },
                  {
                    name: "status",
                    label: t("datasets.status.label"),
                    value: status,
                    options: STATUSES.map((value) => ({
                      value,
                      label:
                        value === "all" ? t("datasets.statusAll") : t(`datasets.status.${value}`),
                    })),
                  },
                  {
                    name: "sort",
                    label: t("workspace.sortBy"),
                    value: sort,
                    options: SORTS.map((value) => ({ value, label: t(`datasets.sort.${value}`) })),
                  },
                ]}
              />
            </Fold>
          )}
          {datasets.data.items.length === 0 ? (
            <EmptyState
              icon="table"
              title={t("workspace.noMatchTitle")}
              body={t("workspace.noMatchBody")}
            />
          ) : (
            <FileList files={datasets.data.items} />
          )}
          <Pager
            total={datasets.data.total ?? datasets.data.items.length}
            offset={offset}
            shown={datasets.data.items.length}
            limit={PAGE_SIZE}
            href={(next) =>
              `/datasets${query({ q, sort, kind: kind === "all" ? "" : kind, status: status === "all" ? "" : status, offset: next })}`
            }
          />
        </Section>
      )}
    </>
  );
}
