import Link from "next/link";
import { useFormatter, useTranslations } from "next-intl";

import { apiErrorKey } from "@/lib/api-errors";
import type { AnalysisRun, Dataset } from "@dataanalix/shared-types";

import { Badge } from "./badge";
import { Card, Section } from "./card";

type Step = { op: string; cells_changed: number; rows_removed: number };
type Result = {
  result_dataset_id?: string;
  rows_before?: number;
  rows_after?: number;
  cells_changed?: number;
  steps?: Step[];
};

/** The cleaned copies made from a dataset, and every attempt to make one. */
export function DatasetVersions({
  versions,
  runs,
}: {
  versions: Dataset[];
  runs: AnalysisRun[];
}) {
  const t = useTranslations("cleaning");
  const errors = useTranslations("errors");
  const format = useFormatter();
  const cleanings = runs.filter((run) => run.operation === "clean");
  if (versions.length === 0 && cleanings.length === 0) return null;
  const when = (text: string) => format.dateTime(new Date(text), "date");
  const names = new Map(versions.map((version) => [version.id, version.name]));

  return (
    <>
      {versions.length > 0 && (
        <Section title={t("versions")}>
          <Card className="!p-0">
            <ul className="divide-y divide-line">
              {versions.map((version) => (
                <li key={version.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <Link
                    href={`/datasets/${version.id}`}
                    className="min-w-0 flex-1 truncate font-medium text-brand-700 hover:underline"
                  >
                    {version.name}
                  </Link>
                  <span className="text-xs text-muted">{when(version.created_at)}</span>
                </li>
              ))}
            </ul>
          </Card>
        </Section>
      )}
      {cleanings.length > 0 && (
        <Section title={t("history")}>
          <Card className="!p-0">
            <ul className="divide-y divide-line text-sm">
              {cleanings.map((run) => {
                const result = (run.result ?? {}) as Result;
                const asked = (run.parameters.steps ?? []) as { op: string }[];
                const made = result.result_dataset_id;
                return (
                  <li key={run.id} className="flex flex-col gap-1 px-4 py-3">
                    <span className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{when(run.created_at)}</span>
                      <Badge tone={run.status === "succeeded" ? "good" : "bad"}>
                        {t(`outcome.${run.status === "succeeded" ? "succeeded" : "failed"}`)}
                      </Badge>
                      {made && names.has(made) && (
                        <Link href={`/datasets/${made}`} className="text-brand-700 underline">
                          {names.get(made)}
                        </Link>
                      )}
                      {made && !names.has(made) && (
                        <span className="text-xs text-muted">{t("versionDeleted")}</span>
                      )}
                    </span>
                    <span className="break-words text-muted">
                      {asked.map((step) => t(`ops.${step.op as "trim"}`)).join(" → ")}
                    </span>
                    {run.status === "succeeded" ? (
                      <span className="text-xs text-muted">
                        {t("runResult", {
                          before: format.number(result.rows_before ?? 0),
                          after: format.number(result.rows_after ?? 0),
                          cells: result.cells_changed ?? 0,
                        })}
                      </span>
                    ) : (
                      <span className="text-xs text-red-700">
                        {errors(apiErrorKey(run.error_message ?? ""), { max: "" })}
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          </Card>
        </Section>
      )}
    </>
  );
}
