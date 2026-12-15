import { useFormatter, useTranslations } from "next-intl";

import type { AnalysisRun } from "@dataanalix/shared-types";

import { Card } from "./card";

type Stored = {
  rows_total?: number;
  rows_used?: number;
  engine?: string;
  duration_ms?: number;
  data?: unknown;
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
      <Card>
        <p className="text-sm">
          {t("cleaningResult", {
            before: format.number(result.rows_before ?? 0),
            after: format.number(result.rows_after ?? 0),
            cells: format.number(result.cells_changed ?? 0),
          })}
        </p>
      </Card>
    );
  }
  return (
    <Card className="flex flex-col gap-3">
      {typeof result.rows_used === "number" && (
        <p className="text-sm text-muted">{t("rowsUsed", { count: result.rows_used })}</p>
      )}
      <pre className="max-h-[32rem] overflow-auto rounded-lg bg-canvas p-3 text-xs break-words whitespace-pre-wrap">
        {JSON.stringify(result.data ?? result, null, 2)}
      </pre>
    </Card>
  );
}
