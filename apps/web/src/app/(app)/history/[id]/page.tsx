import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { Card, PageHeader, Section } from "@/components/card";
import { ActionForm } from "@/components/action-form";
import { RunResult } from "@/components/run-result";
import { ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { VerificationDetails } from "@/components/verification-view";
import { verifyRun } from "@/actions/analyst";
import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { AnalysisRun, Dataset, Verification } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("history"))("run") };
}

const TONE = { queued: "neutral", running: "wait", succeeded: "good", failed: "bad" } as const;

export default async function RunPage({ params }: PageProps<"/history/[id]">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const [t, format, result] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<AnalysisRun>(`/analysis-runs/${id}`),
  ]);
  if (!result.ok) {
    // Someone else's run looks exactly like one that does not exist.
    if (result.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const run = result.data;
  const checkable = run.status === "succeeded" && run.operation !== "clean";
  const [dataset, checks] = await Promise.all([
    api<Dataset>(`/datasets/${run.dataset_id}`),
    checkable
      ? api<{ items: Verification[] }>(`/analysis-runs/${id}/verifications`)
      : Promise.resolve(null),
  ]);
  const verifications = checks?.ok ? checks.data.items : [];
  const when = (value: string | null) =>
    value ? format.dateTime(new Date(value), { dateStyle: "medium", timeStyle: "short" }) : null;
  const operation =
    run.operation === "clean"
      ? t("history.cleaning")
      : t.has(`history.operations.${run.operation}` as "history.operations.summary")
        ? t(`history.operations.${run.operation}` as "history.operations.summary")
        : run.operation;
  const facts: [string, string | null][] = [
    [t("history.recorded"), when(run.created_at)],
    [t("history.started"), when(run.started_at)],
    [t("history.finished"), when(run.finished_at)],
  ];

  return (
    <>
      <TextLink href="/history">← {t("history.back")}</TextLink>
      <PageHeader
        title={operation}
        description={dataset.ok ? dataset.data.name : undefined}
        actions={<Badge tone={TONE[run.status]}>{t(`history.status.${run.status}`)}</Badge>}
      />
      <Card className="flex flex-col gap-4">
        <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {facts.map(([label, value]) =>
            value ? (
              <div key={label} className="min-w-0">
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="font-medium">{value}</dd>
              </div>
            ) : null,
          )}
          {dataset.ok && (
            <div className="min-w-0">
              <dt className="text-xs text-muted">{t("history.source")}</dt>
              <dd className="break-words">
                <TextLink href={`/datasets/${dataset.data.id}`}>{dataset.data.name}</TextLink>
              </dd>
            </div>
          )}
        </dl>
      </Card>

      {run.status === "failed" && (
        <ErrorState
          message={`${t("history.failedNote")} ${t("history.reason")}: ${t(`errors.${apiErrorKey(run.error_message ?? "")}`, { max: "" })}`}
        />
      )}
      {(run.status === "queued" || run.status === "running") && (
        <p className="text-sm text-muted">{t("history.unfinishedNote")}</p>
      )}
      {run.warnings.length > 0 && (
        <p className="text-sm text-muted">
          {t("history.warnings")}: {run.warnings.join(", ")}
        </p>
      )}

      <Section title={t("history.parameters")}>
        <Card className="!p-0">
          <pre className="max-h-72 overflow-auto p-4 text-xs break-words whitespace-pre-wrap">
            {JSON.stringify(run.parameters, null, 2)}
          </pre>
        </Card>
      </Section>

      {checkable && (
        <Section title={t("verification.details")}>
          <Card className="flex flex-col gap-4">
            <VerificationDetails verification={verifications[0]} />
            <div className="flex flex-col gap-2 border-t border-line pt-3">
              <p className="text-xs text-muted">{t("verification.verifyNote")}</p>
              <ActionForm
                action={verifyRun}
                hidden={{ runId: run.id }}
                submitLabel={t("verification.verifyAgain")}
                variant="secondary"
              />
            </div>
            {verifications.length > 1 && (
              <details>
                <summary className="cursor-pointer text-sm text-brand-700">
                  {t("verification.earlier")}
                </summary>
                <div className="mt-3 flex flex-col gap-4">
                  {verifications.slice(1).map((v) => (
                    <VerificationDetails key={v.id} verification={v} />
                  ))}
                </div>
              </details>
            )}
          </Card>
        </Section>
      )}

      {run.status === "succeeded" && (
        <Section title={t("history.result")}>
          <p className="text-xs text-muted">{t("history.resultNote")}</p>
          {run.result ? <RunResult run={run} /> : <p className="text-sm text-muted">{t("history.noResult")}</p>}
        </Section>
      )}
    </>
  );
}
