import { useFormatter, useTranslations } from "next-intl";

import { apiErrorKey } from "@/lib/api-errors";
import type { AnalysisRun, Dataset } from "@dataanalix/shared-types";

import { Badge } from "./badge";
import { Card, Section } from "./card";
import { Row, Rows } from "./rows";
import { Fold } from "./ui";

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
          <Rows label={t("versions")}>
            {versions.map((version) => (
              <Row
                key={version.id}
                href={`/datasets/${version.id}`}
                icon="table"
                title={version.name}
                note={when(version.created_at)}
              />
            ))}
          </Rows>
        </Section>
      )}
      {cleanings.length > 0 && (
        <Card>
          <Fold label={t("history")}>
            <ul className="flex flex-col gap-4 text-sm">
              {cleanings.map((run) => {
                const result = (run.result ?? {}) as Result;
                const asked = (run.parameters.steps ?? []) as { op: string }[];
                const made = result.result_dataset_id;
                const done = run.status === "succeeded";
                return (
                  <li key={run.id} className="flex flex-col gap-1">
                    <span className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{when(run.created_at)}</span>
                      {!done && <Badge tone="bad">{t("outcome.failed")}</Badge>}
                      {made && !names.has(made) && (
                        <span className="text-muted">{t("versionDeleted")}</span>
                      )}
                    </span>
                    <ul className="list-disc pl-5 text-muted">
                      {asked.map((step, i) => (
                        <li key={i}>{t(`ops.${step.op as "trim"}`)}</li>
                      ))}
                    </ul>
                    {done ? (
                      <span className="text-muted">
                        {t("runResult", {
                          before: format.number(result.rows_before ?? 0),
                          after: format.number(result.rows_after ?? 0),
                          cells: format.number(result.cells_changed ?? 0),
                        })}
                      </span>
                    ) : (
                      <span className="text-red-700">
                        {errors(apiErrorKey(run.error_message ?? ""), { max: "" })}
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          </Fold>
        </Card>
      )}
    </>
  );
}
