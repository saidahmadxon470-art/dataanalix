import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getFormatter, getTranslations } from "next-intl/server";

import { deleteReport } from "@/actions/reports";
import { ActionForm } from "@/components/action-form";
import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader, Section } from "@/components/card";
import { Dialog } from "@/components/dialog";
import { ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { ReportPreview, type PreviewSection } from "@/components/report-preview";
import { VerificationBadge } from "@/components/verification-view";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { fileSize, isUuid } from "@/lib/format";
import type { Report } from "@dataanalix/shared-types";

type Outline = {
  findings: { text: string; status: "verified" | "partially_verified" }[];
  sections: {
    id: string;
    title: string;
    state: "ok" | "withheld" | "error" | "skipped";
    status: "verified" | "partially_verified" | "unverified" | "failed" | null;
    note: string | null;
    rows_used: number | null;
    reused: boolean;
  }[];
  limitations: string[];
  columns_used: Record<string, string | boolean | null> | null;
  /** How the file was read, and what the user should check there. Not in older reports. */
  reading?: { text: string; check: boolean }[];
  /** Every number was confirmed; only the reading of the file is not certain. */
  reading_guessed?: boolean;
  ai: { state: string } | null;
};

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("reports"))("title") };
}

export default async function ReportPage({
  params,
  searchParams,
}: PageProps<"/reports/[id]">) {
  await requireUser();
  const [{ id }, raw] = await Promise.all([params, searchParams]);
  if (!isUuid(id)) notFound();
  const [t, format, result] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Report>(`/reports/${id}`),
  ]);
  if (!result.ok) {
    // Someone else's report looks exactly like one that does not exist.
    if (result.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const report = result.data;
  const outline = report.outline as Outline | null;
  const ready = report.status === "ready";
  const used = outline?.columns_used
    ? Object.entries(outline.columns_used).filter(([role, value]) => typeof value === "string" && role)
    : [];
  const shown = new Map(
    ((report.content?.sections ?? []) as PreviewSection[]).map((section) => [section.id, section]),
  );
  const aiState = outline?.ai?.state ?? report.ai_state;

  return (
    <>
      <TextLink href="/reports">← {t("reports.title")}</TextLink>
      <PageHeader
        title={report.title}
        description={`${t(`reports.kind.${report.kind}`)} · ${t("reports.madeAt", { date: format.dateTime(new Date(report.created_at), "date") })}`}
        actions={
          <>
            {ready && report.pdf_bytes !== null && (
              <a href={`/api/reports/${report.id}/file?format=pdf`} download className={buttonClass("primary")}>
                {t("reports.downloadPdf")} · {fileSize(format, report.pdf_bytes)}
              </a>
            )}
            {ready && report.xlsx_bytes !== null && (
              <a href={`/api/reports/${report.id}/file?format=xlsx`} download className={buttonClass("secondary")}>
                {t("reports.downloadXlsx")} · {fileSize(format, report.xlsx_bytes)}
              </a>
            )}
            <Dialog
              label={t("reports.delete")}
              title={t("reports.deleteTitle")}
              closeLabel={t("common.close")}
              variant="secondary"
            >
              <p className="mb-4 text-sm text-muted">{t("reports.deleteBody")}</p>
              <ActionForm
                action={deleteReport}
                hidden={{ reportId: report.id }}
                submitLabel={t("reports.deleteConfirm")}
                variant="danger"
              />
            </Dialog>
          </>
        }
      />
      {raw.download === "failed" && <ErrorState message={t("reports.downloadFailed")} />}

      <Card className="flex flex-col gap-3">
        <h2 className="font-semibold">{t("reports.trust")}</h2>
        <p className="flex flex-wrap items-center gap-2 text-sm">
          {report.verification_status ? (
            <VerificationBadge status={report.verification_status} />
          ) : (
            <Badge>{t(`reports.status.${report.status}`)}</Badge>
          )}
          {report.verification_status && (
            <span className="text-muted">
              {outline?.reading_guessed
                ? t("reports.trustReading")
                : t(`verification.note_${report.verification_status}`)}
            </span>
          )}
        </p>
        <p className="text-sm text-muted">
          {t("reports.sourceFile")}:{" "}
          <TextLink href={`/datasets/${report.dataset_id}`}>{report.dataset_name}</TextLink> ·{" "}
          {report.project_name}
        </p>
        {used.length > 0 && (
          <p className="text-sm text-muted">
            {t("reports.columnsUsed")}:{" "}
            {used.map(([role, name]) => `${t(`reports.role_${role}` as "reports.role_date")}: ${name}`).join(" · ")}
          </p>
        )}
      </Card>

      {outline?.reading && outline.reading.length > 0 && (
        <Section title={t("reading.heading")}>
          <ul className="flex flex-col gap-1.5 text-sm">
            {outline.reading.map((note) => (
              <li key={note.text} className={note.check ? "text-amber-800" : "text-muted"}>
                {note.check && <span className="font-medium">{t("reading.check")} </span>}
                {note.text}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {outline && outline.findings.length > 0 && (
        <Section title={t("reports.findings")}>
          <p className="text-sm text-muted">{t("reports.findingsNote")}</p>
          <ul className="flex flex-col gap-2">
            {outline.findings.map((finding, index) => (
              <li key={index} className="flex flex-wrap items-center gap-2 text-sm">
                <span>{finding.text}</span>
                <VerificationBadge status={finding.status} />
              </li>
            ))}
          </ul>
        </Section>
      )}

      {outline && (
        <Section title={t("reports.sections")}>
          <p className="text-sm text-muted">{t("reports.preview.shown")}</p>
          <ul className="flex flex-col gap-2">
            {outline.sections.map((section) => (
              <li
                key={section.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-card border border-line bg-surface p-3 text-sm"
              >
                <div className="min-w-0">
                  <span className="font-medium break-words">{section.title}</span>
                  <p className="text-muted">
                    {section.state === "withheld"
                      ? t("reports.notShown")
                      : (section.note ??
                        [
                          section.rows_used !== null && t("reports.rowsUsed", { count: section.rows_used }),
                          section.reused && t("reports.reused"),
                        ]
                          .filter(Boolean)
                          .join(" · "))}
                  </p>
                </div>
                {section.status && <VerificationBadge status={section.status} />}
                {section.state === "ok" && shown.get(section.id)?.view && (
                  <div className="mt-2 w-full">
                    <ReportPreview view={shown.get(section.id)!.view!} />
                  </div>
                )}
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section title={t("reports.aiTitle")}>
        <p className="text-sm text-muted">{t(`reports.ai_${aiState}` as "reports.ai_off")}</p>
      </Section>

      {outline && outline.limitations.length > 0 && (
        <Section title={t("reports.limitations")}>
          <ul className="list-disc pl-5 text-sm text-muted">
            {outline.limitations.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </Section>
      )}
    </>
  );
}
