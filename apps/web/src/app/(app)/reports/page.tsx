import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { PageHeader } from "@/components/card";
import { ListFilters, Pager } from "@/components/list-tools";
import { EmptyState, ErrorState } from "@/components/states";
import { VerificationBadge } from "@/components/verification-view";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { fileSize, isUuid } from "@/lib/format";
import { PAGE_SIZE, offsetOf, one, query } from "@/lib/list-query";
import type { Page, ReportListItem } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("reports"))("title") };
}

export default async function ReportsPage({ searchParams }: PageProps<"/reports">) {
  await requireUser();
  const raw = await searchParams;
  const q = one(raw, "q").trim().slice(0, 100);
  const datasetId = isUuid(one(raw, "dataset_id")) ? one(raw, "dataset_id") : "";
  const projectId = isUuid(one(raw, "project_id")) ? one(raw, "project_id") : "";
  const offset = offsetOf(raw);
  const filters = { q, dataset_id: datasetId, project_id: projectId };

  const [t, format, reports] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Page<ReportListItem>>(`/reports${query({ limit: PAGE_SIZE, offset, ...filters })}`),
  ]);
  const filtered = Object.values(filters).some(Boolean);
  // The default title already names the kind and the dataset; say each only once.
  const meta = (report: ReportListItem) =>
    [
      !report.title.includes(t(`reports.kind.${report.kind}`)) && t(`reports.kind.${report.kind}`),
      !report.title.includes(report.dataset_name) && report.dataset_name,
      report.project_name,
      format.dateTime(new Date(report.created_at), "date"),
    ]
      .filter(Boolean)
      .join(" · ");

  return (
    <>
      <PageHeader title={t("reports.title")} description={t("reports.intro")} />
      <ListFilters
        action="/reports"
        q={q}
        placeholder={t("reports.searchPlaceholder")}
        active={filtered}
        hidden={{ dataset_id: datasetId, project_id: projectId }}
      />
      {!reports.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : reports.data.items.length === 0 ? (
        filtered ? (
          <EmptyState icon="report" title={t("workspace.noMatchTitle")} body={t("workspace.noMatchBody")} />
        ) : (
          <EmptyState
            icon="report"
            title={t("reports.emptyTitle")}
            body={t("reports.emptyBody")}
            action={
              <Link href="/datasets" className={buttonClass("primary")}>
                {t("nav.datasets")}
              </Link>
            }
          />
        )
      ) : (
        <>
          <ul className="flex flex-col gap-3">
            {reports.data.items.map((report) => (
              <li
                key={report.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-line bg-surface p-4"
              >
                <div className="min-w-0">
                  <Link href={`/reports/${report.id}`} className="font-semibold break-words hover:underline">
                    {report.title}
                  </Link>
                  <p className="mt-1 text-sm break-words text-muted">
                    {meta(report)}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {report.verification_status ? (
                    <VerificationBadge status={report.verification_status} />
                  ) : (
                    <Badge>{t(`reports.status.${report.status}`)}</Badge>
                  )}
                  {report.status === "ready" && report.pdf_bytes !== null && (
                    <a
                      href={`/api/reports/${report.id}/file?format=pdf`}
                      download
                      className={buttonClass("secondary")}
                    >
                      {t("reports.pdfSize", { size: fileSize(format, report.pdf_bytes) })}
                    </a>
                  )}
                  {report.status === "ready" && report.xlsx_bytes !== null && (
                    <a
                      href={`/api/reports/${report.id}/file?format=xlsx`}
                      download
                      className={buttonClass("secondary")}
                    >
                      {t("reports.xlsxSize", { size: fileSize(format, report.xlsx_bytes) })}
                    </a>
                  )}
                </div>
              </li>
            ))}
          </ul>
          <Pager
            total={reports.data.total ?? reports.data.items.length}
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
