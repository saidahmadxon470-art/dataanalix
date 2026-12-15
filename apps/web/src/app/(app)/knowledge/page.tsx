import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { Icon } from "@/components/icons";
import { ListFilters, Pager } from "@/components/list-tools";
import { EmptyState, ErrorState } from "@/components/states";
import { api } from "@/lib/api";
import { CATEGORIES, LANGUAGES, STATUSES, STATUS_TONE } from "@/lib/knowledge";
import { PAGE_SIZE, offsetOf, one, query } from "@/lib/list-query";
import type { KnowledgeEntryItem, Page } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("knowledge"))("title") };
}

const pick = <T extends string>(value: string, allowed: readonly T[]) =>
  (allowed as readonly string[]).includes(value) ? value : "";

export default async function KnowledgePage({ searchParams }: PageProps<"/knowledge">) {
  const raw = await searchParams;
  const q = one(raw, "q").trim().slice(0, 100);
  const category = pick(one(raw, "category"), CATEGORIES);
  const language = pick(one(raw, "language"), LANGUAGES);
  const status = pick(one(raw, "status"), STATUSES);
  const offset = offsetOf(raw);
  const [t, format, entries] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Page<KnowledgeEntryItem>>(
      `/knowledge/entries${query({ limit: PAGE_SIZE, offset, q, category, language, status })}`,
    ),
  ]);
  if (!entries.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const filtered = q !== "" || category !== "" || language !== "" || status !== "";
  const create = (
    <Link href="/knowledge/new" className={buttonClass("primary")}>
      <Icon name="plus" className="size-4" />
      {t("knowledge.newEntry")}
    </Link>
  );

  return (
    <>
      <PageHeader
        title={t("knowledge.title")}
        description={t("knowledge.intro")}
        actions={
          <>
            <Link href="/knowledge/sources" className={buttonClass("secondary")}>
              {t("knowledge.sourcesLink")}
            </Link>
            {create}
          </>
        }
      />
      <ListFilters
        action="/knowledge"
        q={q}
        placeholder={t("knowledge.searchPlaceholder")}
        active={filtered}
        selects={[
          {
            name: "category",
            label: t("knowledge.category"),
            value: category,
            options: [
              { value: "", label: t("knowledge.categoryAll") },
              ...CATEGORIES.map((value) => ({
                value,
                label: t(`knowledge.category_${value}`),
              })),
            ],
          },
          {
            name: "language",
            label: t("knowledge.language"),
            value: language,
            options: [
              { value: "", label: t("knowledge.languageAll") },
              ...LANGUAGES.map((value) => ({ value, label: t(`knowledge.lang_${value}`) })),
            ],
          },
          {
            name: "status",
            label: t("knowledge.status"),
            value: status,
            options: [
              { value: "", label: t("knowledge.statusAll") },
              ...STATUSES.map((value) => ({ value, label: t(`knowledge.status_${value}`) })),
            ],
          },
        ]}
      />
      {entries.data.items.length === 0 ? (
        filtered ? (
          <EmptyState icon="book" title={t("workspace.noMatchTitle")} body={t("workspace.noMatchBody")} />
        ) : (
          <EmptyState icon="book" title={t("knowledge.noneTitle")} body={t("knowledge.none")} action={create} />
        )
      ) : (
        <>
          <Card className="!p-0">
            <ul className="divide-y divide-line">
              {entries.data.items.map((item) => (
                <li key={item.id} className="flex items-center gap-4 px-4 py-3">
                  <Icon name="book" className="size-4 text-brand-600" />
                  <span className="min-w-0 flex-1">
                    <Link
                      href={`/knowledge/${item.id}`}
                      className="block truncate font-medium hover:underline"
                    >
                      {item.title}
                    </Link>
                    <span className="block truncate text-xs text-muted">
                      {[
                        t("knowledge.entryLine", {
                          category: t(`knowledge.category_${item.category}`),
                          language: t(`knowledge.lang_${item.language}`),
                          n: item.version_no,
                        }),
                        item.source_name ?? "-",
                        format.dateTime(new Date(item.updated_at), "date"),
                      ].join(" · ")}
                    </span>
                  </span>
                  {item.active_version_no !== null && item.status !== "archived" && (
                    <Badge tone="brand">
                      {t("knowledge.liveVersion", { n: item.active_version_no })}
                    </Badge>
                  )}
                  <Badge tone={STATUS_TONE[item.status]}>{t(`knowledge.status_${item.status}`)}</Badge>
                </li>
              ))}
            </ul>
          </Card>
          <Pager
            total={entries.data.total ?? entries.data.items.length}
            offset={offset}
            shown={entries.data.items.length}
            limit={PAGE_SIZE}
            href={(next) => `/knowledge${query({ q, category, language, status, offset: next })}`}
          />
        </>
      )}
    </>
  );
}
