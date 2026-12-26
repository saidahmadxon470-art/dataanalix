import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { getFormatter, getTranslations } from "next-intl/server";

import { verifyRun } from "@/actions/analyst";
import { ActionForm } from "@/components/action-form";
import { Badge } from "@/components/badge";
import { Card, Section } from "@/components/card";
import { RunResult } from "@/components/run-result";
import { ErrorState } from "@/components/states";
import { BackLink, Fold } from "@/components/ui";
import { VerificationDetails } from "@/components/verification-view";
import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { AnalysisRun, Dataset, Verification } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("history"))("run") };
}

const TONE = { queued: "neutral", running: "wait", succeeded: "good", failed: "bad" } as const;

function Exact({ title, value }: { title: string; value: unknown }) {
  return (
    <div className="min-w-0">
      <h3 className="text-sm font-semibold">{title}</h3>
      <pre className="mt-1 max-h-96 overflow-auto rounded-lg bg-canvas p-3 text-xs break-words whitespace-pre-wrap">
        {JSON.stringify(value, null, 2)}
      </pre>
    </div>
  );
}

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
  const known = (key: string) => (t.has(key as "history.cleaning") ? t(key as "history.cleaning") : null);
  const operation =
    run.operation === "clean"
      ? t("history.cleaning")
      : (known(`history.operations.${run.operation}`) ?? run.operation);

  return (
    <>
      <BackLink href="/history">{t("history.back")}</BackLink>
      <div className="px-1">
        <h1 className="flex flex-wrap items-center gap-3 text-2xl font-bold tracking-tight break-words">
          {operation}
          <Badge tone={TONE[run.status]}>{t(`history.status.${run.status}`)}</Badge>
        </h1>
        <p className="mt-1 flex flex-wrap gap-x-4 text-muted">
          {dataset.ok ? (
            <Link href={`/datasets/${dataset.data.id}`} className="break-words underline">
              {dataset.data.name}
            </Link>
          ) : (
            <span>{t("history.fileGone")}</span>
          )}
          <span>
            {format.dateTime(new Date(run.created_at), { dateStyle: "medium", timeStyle: "short" })}
          </span>
        </p>
      </div>

      {run.status === "failed" && (
        <ErrorState
          message={`${t("history.failedNote")} ${t("history.reason")}: ${t(`errors.${apiErrorKey(run.error_message ?? "")}`, { max: "" })}`}
        />
      )}
      {(run.status === "queued" || run.status === "running") && (
        <p className="px-1 text-muted">{t("history.unfinishedNote")}</p>
      )}

      {run.status === "succeeded" && (
        <Card className="flex min-w-0 flex-col gap-4">
          {run.result ? <RunResult run={run} /> : <p className="text-muted">{t("history.noResult")}</p>}
          {run.warnings.length > 0 && (
            <ul className="flex flex-col gap-1 text-sm text-amber-800">
              {run.warnings.map((code) => (
                <li key={code}>{known(`history.warn.${code}`) ?? code}</li>
              ))}
            </ul>
          )}
        </Card>
      )}

      {checkable && (
        <Section title={t("verification.methodTitle")}>
          <Card className="flex flex-col gap-4">
            <VerificationDetails verification={verifications[0]} />
            <div className="flex flex-col items-start gap-2 border-t border-line pt-4">
              <ActionForm
                action={verifyRun}
                hidden={{ runId: run.id }}
                submitLabel={t("verification.verifyAgain")}
                variant="secondary"
              />
              <p className="text-sm text-muted">{t("verification.verifyNote")}</p>
            </div>
            {verifications.length > 1 && (
              <Fold label={t("verification.earlier")}>
                <div className="flex flex-col gap-4">
                  {verifications.slice(1).map((v) => (
                    <VerificationDetails key={v.id} verification={v} />
                  ))}
                </div>
              </Fold>
            )}
          </Card>
        </Section>
      )}

      <Card>
        <Fold label={t("history.exact")}>
          <div className="flex min-w-0 flex-col gap-4">
            <p className="text-sm text-muted">{t("history.resultNote")}</p>
            <Exact title={t("history.parameters")} value={run.parameters} />
            {run.result != null && <Exact title={t("history.result")} value={run.result} />}
          </div>
        </Fold>
      </Card>
    </>
  );
}
