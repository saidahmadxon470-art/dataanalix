import { useFormatter, useTranslations } from "next-intl";

import type { AnalysisRun } from "@dataanalix/shared-types";

import type { Column } from "@/lib/outcome";

import { AverageNotes } from "./average-notes";
import { CountedLine } from "./counted-line";
import { Outcome } from "./outcome";

type Stored = {
  data?: unknown;
  columns?: Column[];
  rows_used?: number;
  rows_total?: number;
  rows_before?: number;
  rows_after?: number;
  cells_changed?: number;
};

/**
 * A stored result as it was kept. Succeeded runs only: a failed run has nothing to show, and
 * nothing here is calculated again, so what is read is what was worked out then.
 */
export function RunResult({ run }: { run: AnalysisRun }) {
  const t = useTranslations("history");
  const format = useFormatter();
  const result = (run.result ?? {}) as Stored;
  if (run.operation === "clean") {
    return (
      <p>
        {t("cleaningResult", {
          before: format.number(result.rows_before ?? 0),
          after: format.number(result.rows_after ?? 0),
          cells: format.number(result.cells_changed ?? 0),
        })}
      </p>
    );
  }
  return (
    <>
      <Outcome
        operation={run.operation}
        data={result.data}
        columns={result.columns ?? []}
        average={run.counted?.average}
      />
      <AverageNotes data={result.data} columns={result.columns} />
      {run.counted && <CountedLine counted={run.counted} />}
      {typeof result.rows_used === "number" && (
        <p className="text-sm text-muted">
          {t("rowsOf", {
            count: result.rows_used,
            total: format.number(result.rows_total ?? result.rows_used),
          })}
        </p>
      )}
    </>
  );
}
