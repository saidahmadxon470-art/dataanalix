import Link from "next/link";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";

import type { AnalystMessage } from "@dataanalix/shared-types";

import { confirmPlan } from "@/actions/analyst";
import type { Column } from "@/lib/outcome";

import { ActionForm } from "./action-form";
import { AverageNotes } from "./average-notes";
import { Card } from "./card";
import { CountedLine } from "./counted-line";
import { FollowUps } from "./follow-ups";
import { Icon } from "./icons";
import { NameNotes } from "./name-notes";
import { NamePicker } from "./name-picker";
import { Outcome } from "./outcome";
import { ISSUES, PlanView } from "./plan-view";
import { Fold } from "./ui";
import { resultsHeading, VerificationBadge, VerificationDetails } from "./verification-view";

/** What the server saves when the model asked back or refused without saying anything. */
const NO_WORDS = "-";

type Answer = NonNullable<AnalystMessage["answer"]>;
type Step = Answer["steps"][number];

/** The words of the model. They always say whose words they are. */
function Words({ children, by }: { children: ReactNode; by?: string }) {
  return (
    <div className="flex gap-3">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-700">
        <Icon name="analyst" className="size-5" />
      </span>
      <div className="min-w-0 pt-1">
        <p className="text-lg leading-relaxed break-words whitespace-pre-wrap">{children}</p>
        {by && <p className="mt-1 text-sm text-muted">{by}</p>}
      </div>
    </div>
  );
}

/**
 * One answer of the assistant: a sentence, then what was calculated for it. What the model wrote
 * and what the engine calculated are kept visibly apart, and a result is called checked only when
 * a separate verifier agreed with it. The checks see the arithmetic, not whether the question was
 * understood: for that each result says in one line what was counted.
 */
export function AnswerView({
  message,
  conversationId,
  latest,
}: {
  message: AnalystMessage;
  conversationId: string;
  latest: boolean;
}) {
  const t = useTranslations("analyst");
  const answer = message.answer;
  if (!answer) {
    return (
      <Card>
        <Words>{message.content}</Words>
      </Card>
    );
  }

  if (answer.status === "clarification" || answer.status === "unsupported") {
    return (
      <Card>
        <Words by={t(answer.status)}>
          {message.content === NO_WORDS ? t(`${answer.status}Empty`) : message.content}
        </Words>
      </Card>
    );
  }

  if (answer.status === "plan" && answer.plan) {
    return <Waiting plan={answer.plan} messageId={message.id} conversationId={conversationId} />;
  }

  const explanation = answer.explanation;
  const done = answer.steps.filter((step) => step.status === "succeeded");
  return (
    <Card className="flex min-w-0 flex-col gap-5">
      {explanation && <Words by={t("interpretationNote")}>{explanation.answer}</Words>}
      {answer.status === "no_result" && <Words>{t("noResult")}</Words>}

      {answer.steps.length > 0 && (
        <section aria-label={t("fromFile")} className="flex min-w-0 flex-col gap-6">
          {answer.steps.map((step, n) => (
            <StepView key={n} step={step} titled={answer.steps.length > 1} />
          ))}
        </section>
      )}

      {done.length > 0 && <Checked answer={answer} />}

      {!explanation && done.length > 0 && (
        <p className="text-sm text-muted">
          {t(
            answer.explanation_state === "withheld" ||
              answer.explanation_state === "unavailable" ||
              answer.explanation_state === "blocked"
              ? answer.explanation_state
              : "off",
          )}
        </p>
      )}

      {(answer.plan || answer.steps.length > 0) && (
        <Fold label={t("more")}>
          <More answer={answer} />
        </Fold>
      )}

      {latest && explanation && (
        <FollowUps conversationId={conversationId} questions={explanation.follow_ups} />
      )}
    </Card>
  );
}

/** A plan that waits for the person: which name was meant, or whether to run it at all. */
function Waiting({
  plan,
  messageId,
  conversationId,
}: {
  plan: NonNullable<Answer["plan"]>;
  messageId: string;
  conversationId: string;
}) {
  const t = useTranslations("analyst");
  const awaiting = plan.state === "awaiting";
  const picker = awaiting && plan.choices.length > 0 && (
    <NamePicker conversationId={conversationId} messageId={messageId} choices={plan.choices} />
  );
  // It only asks which name was meant; the plan itself is a detail.
  if (plan.confirmation_reason === "name_missing") {
    return (
      <Card className="flex min-w-0 flex-col gap-4">
        {picker || (
          <div className="flex flex-col gap-1 break-words">
            {plan.choices.map((choice, n) => (
              <p key={n}>{t("nameMissing", { column: choice.column, written: choice.written })}</p>
            ))}
            <p className="text-sm text-muted">
              {t(plan.state === "run" ? "namePickedNote" : "nameSkippedNote")}
            </p>
          </div>
        )}
        <Fold label={t("more")}>
          <PlanView plan={plan} />
        </Fold>
      </Card>
    );
  }
  return (
    <Card className="flex min-w-0 flex-col gap-4">
      <div>
        <h3 className="text-lg font-semibold">{t("planStatus")}</h3>
        {plan.confirmation_reason && (
          <p className="text-sm text-muted">
            {t(`confirmReason_${plan.confirmation_reason}` as "confirmReason_partial")}
          </p>
        )}
      </div>
      <PlanView plan={plan} />
      {awaiting ? (
        <div className="flex flex-col gap-3 border-t border-line pt-4">
          <p className="text-sm text-muted">{t("planNotCalculated")}</p>
          {picker || (
            <ActionForm
              action={confirmPlan}
              hidden={{ conversationId, messageId }}
              submitLabel={t("runPlan")}
            />
          )}
        </div>
      ) : (
        <p className="border-t border-line pt-4 text-sm text-muted">
          {t(plan.state === "run" ? "planRunNote" : "planSkippedNote")}
        </p>
      )}
    </Card>
  );
}

function StepView({ step, titled }: { step: Step; titled: boolean }) {
  const t = useTranslations("analyst");
  const v = useTranslations("verification");
  const result = step.result as { data?: unknown; columns?: Column[] } | null | undefined;
  const title = titled && (
    <h3 className="text-lg font-semibold tracking-tight break-words">{step.title || t("step")}</h3>
  );
  if (step.status === "failed") {
    return (
      <div className="flex min-w-0 flex-col gap-2">
        {title}
        <p role="status" className="text-red-700">
          {t("stepFailed")}{" "}
          {step.error_code && ISSUES.includes(step.error_code)
            ? t(`issue_${step.error_code}` as "issue_no_data")
            : t("failed_other", { code: step.error_code ?? "-" })}
        </p>
      </div>
    );
  }
  return (
    <div className="flex min-w-0 flex-col gap-3">
      {title}
      {step.verification?.status === "failed" ? (
        <p role="alert" className="text-red-700">
          {v("stepFailedHidden")}
        </p>
      ) : step.empty ? (
        <p role="status" className="text-amber-800">
          {t("emptyResult")}
        </p>
      ) : (
        <>
          <Outcome
            operation={step.operation}
            data={result?.data}
            columns={result?.columns ?? []}
            average={step.counted?.average}
          />
          <AverageNotes data={result?.data} columns={result?.columns} asked={step.counted?.average} />
        </>
      )}
      {step.counted ? (
        <CountedLine counted={step.counted} leftOut={step.left_out} />
      ) : (
        step.columns.length > 0 && ( // an older answer
          <p className="text-sm text-muted break-words">
            {t("columnsUsed")}: {step.columns.join(", ")}
          </p>
        )
      )}
      <NameNotes names={step.names} />
    </div>
  );
}

/** Whether the numbers were calculated a second time, in one line; never better than it was. */
function Checked({ answer }: { answer: Answer }) {
  const v = useTranslations("verification");
  const status = resultsHeading(answer.verification_status);
  const tone = {
    verified: "bg-brand-50 text-ink",
    partially_verified: "bg-amber-50 text-amber-900",
    unverified: "bg-amber-50 text-amber-900",
    failed: "bg-red-50 text-red-800",
  }[status];
  return (
    <p className={`flex items-start gap-2 rounded-lg px-3.5 py-2.5 text-sm ${tone}`}>
      <Icon name={status === "verified" ? "shield" : "alert"} className="size-5 shrink-0" />
      <span className="min-w-0">
        <strong className="block font-semibold">{v(`heading_${status}`)}</strong>
        {v(`note_${status}`)}
      </span>
    </p>
  );
}

/** Everything a specialist asks about an answer, in one place. */
function More({ answer }: { answer: Answer }) {
  const t = useTranslations("analyst");
  const v = useTranslations("verification");
  const { explanation, plan } = answer;
  return (
    <div className="flex min-w-0 flex-col gap-5 border-t border-line pt-4">
      {plan && <PlanView plan={plan} done />}
      {explanation?.method && (
        <div className="text-sm">
          <h3 className="font-semibold">{t("method")}</h3>
          <p className="break-words">{explanation.method}</p>
        </div>
      )}
      {(explanation?.assumptions.length ?? 0) > 0 && (
        <div className="text-sm">
          <h3 className="font-semibold">{t("assumptions")}</h3>
          <ul className="mt-1 list-disc pl-5 break-words">
            {explanation!.assumptions.map((one) => (
              <li key={one}>{one}</li>
            ))}
          </ul>
        </div>
      )}
      {(explanation?.domain_notes?.length ?? 0) > 0 && (
        <div className="text-sm">
          <h3 className="font-semibold">{t("domainNotes")}</h3>
          <p className="text-muted">{t("domainNotesNote")}</p>
          <ul className="mt-2 flex flex-col gap-2 break-words">
            {explanation!.domain_notes!.map(({ text, source }) => (
              <li key={text}>
                {text}
                <span className="block text-xs text-muted">
                  {t("domainSource", {
                    title: source.title,
                    n: source.version_no,
                    source: source.source_name ?? t("domainSourceUnknown"),
                  })}{" "}
                  {source.source_url?.startsWith("https://") && (
                    <a
                      href={source.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-brand-700 underline"
                    >
                      {source.source_url}
                    </a>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {answer.steps
        .filter((step) => step.status === "succeeded")
        .map((step, n) => (
          <div key={n} className="flex min-w-0 flex-col gap-2 text-sm">
            <h3 className="flex flex-wrap items-center gap-2 font-semibold">
              {step.title || t("step")}
              <VerificationBadge status={step.verification?.status ?? "unverified"} />
            </h3>
            <p className="flex flex-wrap gap-x-4 text-muted">
              {typeof step.result?.rows_used === "number" && (
                <span>{t("rowsUsed", { count: step.result.rows_used })}</span>
              )}
              {step.run_id && (
                <Link href={`/history/${step.run_id}`} className="text-brand-700 underline">
                  {t("historyLink")}
                </Link>
              )}
            </p>
            {!step.verification && <p className="text-muted">{v("olderAnswer")}</p>}
            <Fold label={v("details")} open={step.verification?.status === "failed"}>
              <VerificationDetails verification={step.verification} />
            </Fold>
          </div>
        ))}
    </div>
  );
}
