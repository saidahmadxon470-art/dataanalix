import { useTranslations } from "next-intl";

import type { AnalystPlan } from "@dataanalix/shared-types";

import { CountedLine } from "./counted-line";
import { NameNotes } from "./name-notes";

const SEPARATOR = ", ";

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
const LIMITS = ["steps_cut", "profile_missing", "partial"];

/**
 * What the assistant understood and what is calculated for it. Everything here was checked on the
 * server against the file; nothing has been calculated by the time a plan waits for a yes. Once it
 * is `done`, the answer itself shows the steps, and here are only those that could not be run.
 */
export function PlanView({ plan, done = false }: { plan: AnalystPlan; done?: boolean }) {
  const t = useTranslations("analyst");
  const known = (list: string[], prefix: string, value: string) =>
    list.includes(value) ? t(`${prefix}_${value}` as "issue_no_data") : value;

  const steps = done ? plan.steps.filter((step) => step.issues.length > 0) : plan.steps;

  return (
    <section className="flex min-w-0 flex-col gap-4 text-sm" aria-label={t("planTitle")}>
      <div>
        <h3 className="font-semibold">{t("planUnderstood")}</h3>
        <p className="break-words">{plan.objective || plan.question}</p>
        <p className="mt-0.5 break-words text-muted">
          {t("planFile", { name: plan.dataset.name, version: t(plan.dataset.version) })}
        </p>
      </div>

      {steps.length > 0 && (
        <div>
          <h3 className="font-semibold">{t("planSteps")}</h3>
          <ol className="mt-1 flex flex-col gap-2">
            {steps.map((step) => (
              <li key={step.n} className="flex gap-2.5">
                {plan.steps.length > 1 && (
                  <span className="figure flex size-6 shrink-0 items-center justify-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">
                    {step.n}
                  </span>
                )}
                <div className="flex min-w-0 flex-col gap-1 break-words">
                  <p className="font-medium">{step.title || t("step")}</p>
                  {step.why && <p className="text-muted">{step.why}</p>}
                  {step.counted ? (
                    <CountedLine counted={step.counted} planned />
                  ) : (
                    step.columns.length > 0 && (
                      <p className="text-muted">
                        {t("columnsUsed")}: {step.columns.join(SEPARATOR)}
                      </p>
                    )
                  )}
                  <NameNotes names={step.names} />
                  {step.issues.length > 0 && (
                    <p role="status" className="text-red-700">
                      {t("planCannotRun")}{" "}
                      {step.issues.map((code) => known(ISSUES, "issue", code)).join(SEPARATOR)}
                    </p>
                  )}
                </div>
              </li>
            ))}
          </ol>
        </div>
      )}

      {(plan.assumptions.length > 0 || plan.limitations.length > 0) && (
        <div>
          <h3 className="font-semibold">{t("planAssumptions")}</h3>
          <ul className="mt-1 list-disc pl-5 break-words">
            {plan.assumptions.map((one) => (
              <li key={one}>{one}</li>
            ))}
            {plan.limitations.map((code) => (
              <li key={code}>{known(LIMITS, "limit", code)}</li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
