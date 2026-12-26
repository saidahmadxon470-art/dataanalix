import { useTranslations } from "next-intl";

import type { AnalystPlan } from "@dataanalix/shared-types";

import { Badge } from "./badge";
import { CountedLine } from "./counted-line";
import { NameNotes } from "./name-notes";

const CHECK = "✓";
const CROSS = "✗";
const SEPARATOR = ", ";
const DOT = ".";

export const ISSUES = [
  "unknown_column",
  "missing_column",
  "not_numeric",
  "not_date",
  "needs_two_columns",
  "same_column",
  "no_data",
  "profile_not_ready",
  "unsupported_kind",
  "invalid_step",
  "missing_measure",
  "bad_filter",
  "unknown_names",
];
const KINDS = [
  "summary",
  "frequency",
  "aggregate",
  "ranking",
  "compare",
  "trend",
  "correlation",
  "distribution",
  "duplicates",
];
const OUTPUTS = [
  "statistics",
  "value_counts",
  "grouped_table",
  "ranking",
  "comparison",
  "time_series",
  "correlations",
  "distribution",
  "duplicate_count",
];
const CHECKS = [
  "operations_allowed",
  "columns_exist",
  "types_compatible",
  "data_available",
  "within_limits",
];
const LIMITS = ["steps_cut", "profile_missing", "partial"];

/**
 * What the AI understood and what it will calculate, shown before (or with) the numbers.
 * Everything here was checked on the server against the dataset; nothing has been calculated
 * by the time a plan is shown for confirmation.
 */
export function PlanView({ plan }: { plan: AnalystPlan }) {
  const t = useTranslations("analyst");
  const known = (list: string[], prefix: string, value: string | null | undefined) =>
    value && list.includes(value) ? t(`${prefix}_${value}` as "kind_summary") : (value ?? "");

  return (
    <section className="flex min-w-0 flex-col gap-3 text-sm" aria-label={t("planTitle")}>
      <div>
        <h3 className="text-sm font-semibold">{t("planUnderstood")}</h3>
        <p className="break-words">{plan.objective || plan.question}</p>
        <p className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
          <span className="break-words">{plan.dataset.name}</span>
          <Badge tone={plan.dataset.version === "cleaned" ? "brand" : "neutral"}>
            {plan.dataset.version === "cleaned" ? t("cleaned") : t("original")}
          </Badge>
          {plan.columns.length > 0 && (
            <span className="break-words">
              {t("columnsUsed")}: {plan.columns.join(SEPARATOR)}
            </span>
          )}
        </p>
      </div>

      {plan.steps.length > 0 && (
        <div>
          <h3 className="text-sm font-semibold">{t("planSteps")}</h3>
          <ol className="mt-1 flex flex-col gap-2">
            {plan.steps.map((step) => (
              <li key={step.n} className="rounded-lg border border-line p-3">
                <p className="flex flex-wrap items-center gap-2 font-medium break-words">
                  <span>
                    {step.n}
                    {DOT}
                  </span>
                  <span>{step.title || known(KINDS, "kind", step.kind)}</span>
                  <Badge tone="neutral">{known(KINDS, "kind", step.kind)}</Badge>
                </p>
                {step.why && <p className="text-muted break-words">{step.why}</p>}
                {step.counted ? (
                  <CountedLine counted={step.counted} planned />
                ) : (
                  step.columns.length > 0 && (
                    <p className="text-xs text-muted break-words">
                      {t("columnsUsed")}: {step.columns.join(SEPARATOR)}
                    </p>
                  )
                )}
                <NameNotes names={step.names} />
                {step.expected_output && (
                  <p className="text-xs text-muted">
                    {t("planOutput")}: {known(OUTPUTS, "output", step.expected_output)}
                  </p>
                )}
                {step.issues.length > 0 && (
                  <p role="status" className="mt-1 text-xs text-red-700">
                    {t("planCannotRun")}{" "}
                    {step.issues.map((code) => known(ISSUES, "issue", code)).join(SEPARATOR)}
                  </p>
                )}
              </li>
            ))}
          </ol>
        </div>
      )}

      <div>
        <h3 className="text-sm font-semibold">{t("planChecks")}</h3>
        <ul className="mt-1 flex flex-col gap-0.5 text-xs">
          {plan.validation.map((c) => (
            <li key={c.check} className={c.ok ? "text-muted" : "text-red-700"}>
              <span aria-hidden="true">{c.ok ? CHECK : CROSS}</span>{" "}
              {known(CHECKS, "check", c.check)}
            </li>
          ))}
        </ul>
      </div>

      {(plan.assumptions.length > 0 || plan.limitations.length > 0) && (
        <div>
          <h3 className="text-sm font-semibold">{t("planAssumptions")}</h3>
          <ul className="mt-1 list-disc pl-5 break-words">
            {plan.assumptions.map((a) => (
              <li key={a}>{a}</li>
            ))}
            {plan.limitations.map((l) => (
              <li key={l}>{known(LIMITS, "limit", l)}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
