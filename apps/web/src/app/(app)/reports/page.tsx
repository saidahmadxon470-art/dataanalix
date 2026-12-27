import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getLocale, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { PageHeader } from "@/components/card";
import { Dialog } from "@/components/dialog";
import { Icon } from "@/components/icons";
import { ListFilters, Pager } from "@/components/list-tools";
import { Row, Rows } from "@/components/rows";
import { EmptyState, ErrorState } from "@/components/states";
import { VerificationBadge } from "@/components/verification-view";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getDatasets } from "@/lib/data";
import { fileSize, isUuid } from "@/lib/format";
import { PAGE_SIZE, offsetOf, one, query } from "@/lib/list-query";
import type { Page, ReportListItem } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("reports"))("title") };
}

/** Files to choose from in the window; the whole list is one tap further. */
const OFFERED = 8;

export default async function ReportsPage({ searchParams }: PageProps<"/reports">) {
  await requireUser();
  const raw = await searchParams;
  const q = one(raw, "q").trim().slice(0, 100);
  const datasetId = isUuid(one(raw, "dataset_id")) ? one(raw, "dataset_id") : "";
  const projectId = isUuid(one(raw, "project_id")) ? one(raw, "project_id") : "";
  const offset = offsetOf(raw);
  const filters = { q, dataset_id: datasetId, project_id: projectId };

  const [t, format, locale, reports, datasets] = await Promise.all([
    getTranslations(),
    getFormatter(),
    getLocale(),
    api<Page<ReportListItem>>(`/reports${query({ limit: PAGE_SIZE, offset, ...filters })}`),
    getDatasets(),
  ]);
  const filtered = Object.values(filters).some(Boolean);
  const files = datasets.ok ? datasets.data.items.filter((d) => d.status === "ready") : [];
  const day = (iso: string) => format.dateTime(new Date(iso), "date");
  const total = reports.ok ? (reports.data.total ?? reports.data.items.length) : 0;

  const choose = files.length > 0 && (
    <Dialog
      label={t("reports.new")}
      icon="plus"
      title={t("reports.chooseFile")}
      closeLabel={t("common.close")}
    >
      <Rows label={t("reports.chooseFile")}>
        {files.slice(0, OFFERED).map((file) => (
          <Row
            key={file.id}
            href={`/datasets/${file.id}/reports/new`}
            icon="table"
            title={file.name}
            note={day(file.created_at)}
          />
        ))}
      </Rows>
      {files.length > OFFERED && (
        <Link href="/datasets" className={buttonClass("secondary", "mt-4 w-full")}>
          {t("reports.allFiles")}
        </Link>
      )}
    </Dialog>
  );

  return (
    <>
      <PageHeader title={t("reports.title")} description={t("reports.intro")} actions={choose} />
      {(filtered || total > PAGE_SIZE) && (
        <ListFilters
          action="/reports"
          q={q}
          placeholder={t("reports.searchPlaceholder")}
          active={filtered}
          hidden={{ dataset_id: datasetId, project_id: projectId }}
        />
      )}
      {!reports.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : reports.data.items.length === 0 ? (
        filtered ? (
          <EmptyState icon="report" title={t("workspace.noMatchTitle")} body={t("workspace.noMatchBody")} />
        ) : (
          <EmptyState
            icon="report"
            title={t("reports.emptyTitle")}
            body={t(files.length > 0 ? "reports.emptyBody" : "reports.emptyNoFile")}
            action={
              files.length === 0 && (
                <Link href="/datasets" className={buttonClass("primary")}>
                  {t("nav.files")}
                </Link>
              )
            }
          />
        )
      ) : (
        <>
          <ul className="glass min-w-0 divide-y divide-line overflow-hidden rounded-card">
            {reports.data.items.map((report) => (
              <li
                key={report.id}
                className="flex flex-wrap items-center gap-x-4 gap-y-3 px-4 py-3 sm:px-5"
              >
                <Link
                  href={`/reports/${report.id}`}
                  className="flex min-w-0 flex-1 basis-60 items-center gap-3 rounded-md sm:gap-4"
                >
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-brand-50 text-brand-700">
                    <Icon name="report" />
                  </span>
                  <span className="min-w-0">
                    <span className="block font-medium break-words">{report.title}</span>
                    <span className="block text-sm break-words text-muted">
                      {report.title.includes(report.dataset_name)
                        ? day(report.created_at)
                        : t("reports.lineNote", {
                            name: report.dataset_name,
                            date: day(report.created_at),
                          })}
                    </span>
                  </span>
                </Link>
                <span className="flex flex-wrap items-center gap-2">
                  {report.status !== "ready" ? (
                    <Badge>{t(`reports.status.${report.status}`)}</Badge>
                  ) : (
                    report.verification_status &&
                    report.verification_status !== "verified" && (
                      <VerificationBadge status={report.verification_status} />
                    )
                  )}
                  {report.status === "ready" &&
                    ([["pdf", report.pdf_bytes], ["xlsx", report.xlsx_bytes]] as const).map(
                      ([kind, bytes]) =>
                        bytes !== null && (
                          <a
                            key={kind}
                            href={`/api/reports/${report.id}/file?format=${kind}`}
                            download
                            title={fileSize(format, bytes, locale)}
                            className={buttonClass("secondary")}
                          >
                            <Icon name="download" className="size-4" />
                            {t(`reports.${kind}`)}
                          </a>
                        ),
                    )}
                </span>
              </li>
            ))}
          </ul>
          <Pager
            total={total}
            offset={offset}
            shown={reports.data.items.length}
            limit={PAGE_SIZE}
            href={(next) => `/reports${query({ ...filters, offset: next })}`}
          />
        </>
      )}
    </>
  );
}
