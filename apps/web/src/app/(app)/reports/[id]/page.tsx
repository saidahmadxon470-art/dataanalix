import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getFormatter, getLocale, getTranslations } from "next-intl/server";

import { deleteReport } from "@/actions/reports";
import { ActionForm } from "@/components/action-form";
import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, Section } from "@/components/card";
import { Icon } from "@/components/icons";
import { Menu } from "@/components/menu";
import { ErrorState } from "@/components/states";
import { TwoColumns, type Column } from "@/components/two-columns";
import { BackLink, Fold } from "@/components/ui";
import { ReportPreview, type PreviewSection } from "@/components/report-preview";
import { VerificationBadge } from "@/components/verification-view";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { fileSize, isUuid } from "@/lib/format";
import type { Report } from "@dataanalix/shared-types";

type OutlineSection = {
  id: string;
  title: string;
  state: "ok" | "withheld" | "error" | "skipped";
  status: "verified" | "partially_verified" | "unverified" | "failed" | null;
  note: string | null;
  rows_used: number | null;
  reused: boolean;
  /** The days that a comparison goes back to, in words. */
  before: string | null;
};

type Finding = { text: string; status: "verified" | "partially_verified" };

/** What the page shows, worded by the API in the language of the report. */
type Outline = {
  /** The days the report is about. */
  days: string | null;
  figures: { label: string; value: string; note: string | null }[];
  findings: Finding[];
  more_findings: Finding[];
  sections: OutlineSection[];
  limitations: string[];
  columns_used: Record<string, string | boolean | null> | null;
  /** How the file was read, and what the user should check there. Not in older reports. */
  reading?: { text: string; check: boolean }[];
  /** Every number was confirmed; only the reading of the file is not certain. */
  reading_guessed?: boolean;
  ai: {
    state: string;
    summary?: string | null;
    recommendations?: string[];
    caveats?: string[];
  } | null;
};

/** Tables for checking. What they say first is among the big figures already. */
const QUIET = ["daily", "overview", "quantity", "quality"];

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
  const [t, format, locale, result] = await Promise.all([
    getTranslations(),
    getFormatter(),
    getLocale(),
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
  const status = report.verification_status;
  const doubts = outline?.reading?.filter((note) => note.check) ?? [];
  const file = (kind: "pdf" | "xlsx") => `/api/reports/${report.id}/file?format=${kind}`;
  const leftOut = outline?.sections.filter((section) => section.state === "skipped") ?? [];
  // A section that the check did not confirm is never put away.
  const quiet = (section: OutlineSection) =>
    report.kind === "sales" &&
    QUIET.includes(section.id) &&
    section.state === "ok" &&
    section.status === "verified";
  const sections = outline?.sections.filter((section) => section.state !== "skipped") ?? [];
  const ai = outline?.ai?.state === "written" ? outline.ai : null;
  const viewOf = (section: OutlineSection) =>
    section.state === "ok" ? shown.get(section.id)?.view : undefined;
  /** A chart over time takes the whole width; the others stand in two columns between such charts. */
  const inRows = (sections: OutlineSection[]) =>
    sections.reduce<OutlineSection[][]>((rows, section) => {
      const wide = viewOf(section)?.kind === "series";
      const last = rows.at(-1);
      if (!last || wide || viewOf(last[0])?.kind === "series") return [...rows, [section]];
      last.push(section);
      return rows;
    }, []);
  const pane = (section: OutlineSection) => {
    const view = viewOf(section);
    const note = section.state === "withheld" ? t("reports.notShown") : section.note;
    return (
      <Card className="flex w-full min-w-0 flex-col gap-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <h3 className="font-semibold break-words">{section.title}</h3>
            {note && <p className="text-sm break-words text-muted">{note}</p>}
          </div>
          {section.status && section.status !== "verified" && (
            <VerificationBadge status={section.status} />
          )}
        </div>
        {view && (
          <ReportPreview
            view={view}
            now={outline?.days ?? undefined}
            before={section.before ?? undefined}
          />
        )}
      </Card>
    );
  };
  const tall = (section: OutlineSection) => {
    const view = viewOf(section);
    if (view?.kind === "ranking") return 3 + view.top.length + (view.top.length > 5 ? 4 : 0);
    if (view?.kind === "before") return 5;
    return view?.kind === "groups" ? 3 + Math.min(view.rows.length, 8) : 4;
  };

  return (
    <>
      <BackLink href="/reports">{t("reports.title")}</BackLink>
      <div className="flex flex-wrap items-end justify-between gap-4 px-1">
        <div className="min-w-0">
          <h1 className="text-3xl font-bold tracking-tight break-words">{report.title}</h1>
          <p className="mt-1 flex flex-wrap gap-x-4 text-muted">
            <Link href={`/datasets/${report.dataset_id}`} className="break-words underline">
              {report.dataset_name}
            </Link>
            {outline?.days && !report.title.includes(outline.days) && <span>{outline.days}</span>}
            <span>{t("reports.madeOn", { date: format.dateTime(new Date(report.created_at), "date") })}</span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {ready && report.pdf_bytes !== null && (
            <a
              href={file("pdf")}
              download
              title={fileSize(format, report.pdf_bytes, locale)}
              className={buttonClass("primary")}
            >
              <Icon name="download" className="size-4" />
              {t("reports.downloadPdf")}
            </a>
          )}
          {ready && report.xlsx_bytes !== null && (
            <a
              href={file("xlsx")}
              download
              title={fileSize(format, report.xlsx_bytes, locale)}
              className={buttonClass("secondary")}
            >
              <Icon name="download" className="size-4" />
              {t("reports.downloadXlsx")}
            </a>
          )}
          <Menu
            label={t("datasets.more")}
            closeLabel={t("common.close")}
            items={[
              {
                label: t("reports.delete"),
                icon: "trash",
                danger: true,
                dialog: {
                  title: t("reports.deleteTitle"),
                  body: (
                    <div className="flex flex-col gap-4">
                      <p className="text-muted">{t("reports.deleteBody")}</p>
                      <ActionForm
                        action={deleteReport}
                        hidden={{ reportId: report.id }}
                        submitLabel={t("reports.deleteConfirm")}
                        variant="danger"
                      />
                    </div>
                  ),
                },
              },
            ]}
          />
        </div>
      </div>
      {raw.download === "failed" && <ErrorState message={t("reports.downloadFailed")} />}
      {!ready && (
        <Card>
          <Badge>{t(`reports.status.${report.status}`)}</Badge>
        </Card>
      )}

      {outline && outline.figures.length > 0 && (
        <Card>
          <dl className="grid gap-x-6 gap-y-5 sm:grid-cols-2 lg:grid-cols-4">
            {outline.figures.map((figure, index) => (
              <div key={figure.label} className="min-w-0">
                <dt className="text-sm text-muted">{figure.label}</dt>
                <dd>
                  <span
                    className={`figure block font-bold tracking-tight break-words ${index === 0 ? "text-3xl" : "text-2xl"}`}
                  >
                    {figure.value}
                  </span>
                  {figure.note && <span className="text-sm text-muted">{figure.note}</span>}
                </dd>
              </div>
            ))}
          </dl>
        </Card>
      )}

      {outline && outline.findings.length > 0 && (
        <Card>
          <h2 className="text-xl font-semibold tracking-tight">{t("reports.findings")}</h2>
          <Findings items={outline.findings} />
          {outline.more_findings.length > 0 && (
            <Fold label={t("reports.moreFindings")} className="mt-4">
              <Findings items={outline.more_findings} />
            </Fold>
          )}
        </Card>
      )}

      {ai && (
        <Card className="flex flex-col gap-3">
          <h2 className="text-xl font-semibold tracking-tight">{t("reports.aiTitle")}</h2>
          <p className="break-words">{ai.summary}</p>
          {(
            [
              ["aiRecommendations", ai.recommendations],
              ["aiCaveats", ai.caveats],
            ] as const
          ).map(
            ([title, lines]) =>
              lines &&
              lines.length > 0 && (
                <div key={title}>
                  <h3 className="font-semibold">{t(`reports.${title}`)}</h3>
                  <ul className="mt-1 list-disc pl-5">
                    {lines.map((line) => (
                      <li key={line} className="break-words">
                        {line}
                      </li>
                    ))}
                  </ul>
                </div>
              ),
          )}
          <p className="text-sm text-muted">{t("reports.ai_written")}</p>
        </Card>
      )}

      {status && (
        <p
          className={`glass flex items-start gap-2.5 rounded-card px-5 py-4 text-sm ${status === "failed" ? "text-red-800" : ""}`}
        >
          <Icon
            name={status === "verified" ? "shield" : "alert"}
            className={`size-5 shrink-0 ${status === "verified" ? "text-brand-600" : "text-amber-800"}`}
          />
          <span className="min-w-0">
            <strong className="block font-semibold">{t(`verification.heading_${status}`)}</strong>
            {outline?.reading_guessed ? t("reports.trustReading") : t(`verification.note_${status}`)}
          </span>
        </p>
      )}
      {doubts.length > 0 && (
        <ul className="glass flex flex-col gap-1.5 rounded-card px-5 py-4 text-sm text-amber-800">
          {doubts.map((note) => (
            <li key={note.text} className="break-words">
              <span className="font-semibold">{t("reading.check")}</span> {note.text}
            </li>
          ))}
        </ul>
      )}

      {outline && (
        <Section title={t("reports.sections")}>
          {inRows(sections.filter((section) => !quiet(section))).map((row) => (
            <TwoColumnsOrOne
              key={row[0].id}
              items={row.map((section) => ({ key: section.id, tall: tall(section), node: pane(section) }))}
            />
          ))}
          {sections.some(quiet) && (
            <Card>
              <Fold label={t("reports.moreFigures")}>
                <TwoColumns
                  items={sections.filter(quiet).map((section) => ({
                    key: section.id,
                    tall: tall(section),
                    node: (
                      <div className="flex min-w-0 flex-col gap-3">
                        <h3 className="font-semibold break-words">{section.title}</h3>
                        <ReportPreview view={viewOf(section)!} />
                      </div>
                    ),
                  }))}
                />
              </Fold>
            </Card>
          )}
          <p className="px-1 text-sm text-muted">{t("reports.preview.shown")}</p>
        </Section>
      )}

      {outline && (
        <Card>
          <Fold label={t("reports.how")}>
            <div className="flex flex-col gap-5 text-sm">
              {used.length > 0 && (
                <div>
                  <h3 className="font-semibold">{t("reports.columnsUsed")}</h3>
                  <dl className="mt-1 flex flex-wrap gap-x-6 gap-y-1">
                    {used.map(([role, name]) => (
                      <div key={role} className="flex gap-1.5">
                        <dt className="text-muted">{t(`reports.role_${role}` as "reports.role_date")}:</dt>
                        <dd className="break-words">{name}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              )}
              {outline.reading && outline.reading.length > 0 && (
                <div>
                  <h3 className="font-semibold">{t("reading.heading")}</h3>
                  <ul className="mt-1 list-disc pl-5 text-muted">
                    {outline.reading.map((note) => (
                      <li key={note.text}>{note.text}</li>
                    ))}
                  </ul>
                </div>
              )}
              {outline.limitations.length > 0 && (
                <div>
                  <h3 className="font-semibold">{t("reports.limitations")}</h3>
                  <ul className="mt-1 list-disc pl-5 text-muted">
                    {outline.limitations.map((text) => (
                      <li key={text}>{text}</li>
                    ))}
                  </ul>
                </div>
              )}
              {leftOut.length > 0 && (
                <div>
                  <h3 className="font-semibold">{t("reports.leftOut")}</h3>
                  <ul className="mt-1 list-disc pl-5 text-muted">
                    {leftOut.map((section) => (
                      <li key={section.id}>{[section.title, section.note].filter(Boolean).join(": ")}</li>
                    ))}
                  </ul>
                </div>
              )}
              {aiState !== "off" && !ai && (
                <div>
                  <h3 className="font-semibold">{t("reports.aiTitle")}</h3>
                  <p className="text-muted">{t(`reports.ai_${aiState}` as "reports.ai_disabled")}</p>
                </div>
              )}
            </div>
          </Fold>
        </Card>
      )}
    </>
  );
}

function Findings({ items }: { items: Finding[] }) {
  return (
    <ul className="mt-4 flex flex-col gap-3">
      {items.map((finding) => (
        <li key={finding.text} className="flex gap-3">
          <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-700">
            <Icon name="lamp" className="size-4" />
          </span>
          <span className="min-w-0 pt-1 break-words">
            {finding.text}{" "}
            {finding.status !== "verified" && <VerificationBadge status={finding.status} />}
          </span>
        </li>
      ))}
    </ul>
  );
}

function TwoColumnsOrOne({ items }: { items: Column[] }) {
  return items.length > 1 ? <TwoColumns items={items} /> : items[0].node;
}
