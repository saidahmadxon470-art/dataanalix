import Link from "next/link";
import { useTranslations } from "next-intl";

import type { AnalystMessage } from "@dataanalix/shared-types";

import { confirmPlan } from "@/actions/analyst";

import { ActionForm } from "./action-form";
import { AverageNotes } from "./average-notes";
import { Badge } from "./badge";
import { Card } from "./card";
import { CountedLine } from "./counted-line";
import { FollowUps } from "./follow-ups";
import { NameNotes } from "./name-notes";
import { NamePicker } from "./name-picker";
import { ISSUES, PlanView } from "./plan-view";
import { ResultTable } from "./result-table";
import { resultsHeading, VerificationBadge, VerificationDetails } from "./verification-view";

/** What the server saves when the model asked back or refused without saying anything. */
const NO_WORDS = "-";

/**
 * One analyst answer. Three kinds of content are kept visibly apart: results (from the analytics
 * engine, with the status a separate verifier gave them), the explanation (written by the AI)
 * and suggestions. A heading says "verified" only when the checks actually passed. The checks see
 * the arithmetic, not whether the question was understood: for that each result says what was
 * counted.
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
  const v = useTranslations("verification");
  const answer = message.answer;
  if (!answer) {
    return <Card className="text-sm break-words whitespace-pre-wrap">{message.content}</Card>;
  }

  if (answer.status === "clarification" || answer.status === "unsupported") {
    return (
      <Card className="flex flex-col gap-2">
        <Badge tone="wait">{t(answer.status)}</Badge>
        <p className="text-sm break-words whitespace-pre-wrap">
          {message.content === NO_WORDS ? t(`${answer.status}Empty`) : message.content}
        </p>
      </Card>
    );
  }

  if (answer.status === "plan" && answer.plan?.confirmation_reason === "name_missing") {
    const { plan } = answer; // it only asks which name was meant; the plan itself is a detail
    return (
      <Card className="flex min-w-0 flex-col gap-4">
        <div>
          <Badge tone="wait">{t("clarification")}</Badge>
        </div>
        {plan.state === "awaiting" ? (
          <NamePicker conversationId={conversationId} messageId={message.id} choices={plan.choices} />
        ) : (
          <div className="flex flex-col gap-1 text-sm break-words">
            {plan.choices.map((choice, n) => (
              <p key={n}>{t("nameMissing", { column: choice.column, written: choice.written })}</p>
            ))}
            <p className="text-xs text-muted">
              {t(plan.state === "run" ? "namePickedNote" : "nameSkippedNote")}
            </p>
          </div>
        )}
        <details>
          <summary className="cursor-pointer text-sm text-brand-700">{t("howPlanned")}</summary>
          <div className="mt-3">
            <PlanView plan={plan} />
          </div>
        </details>
      </Card>
    );
  }

  if (answer.status === "plan" && answer.plan) {
    const plan = answer.plan;
    return (
      <Card className="flex min-w-0 flex-col gap-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="wait">{t("planStatus")}</Badge>
          {plan.confirmation_reason && (
            <span className="text-xs text-muted">{t(`confirmReason_${plan.confirmation_reason}` as "confirmReason_partial")}</span>
          )}
        </div>
        <PlanView plan={plan} />
        {plan.state === "awaiting" && plan.choices.length > 0 ? (
          <div className="flex flex-col gap-3 border-t border-line pt-3">
            <p className="text-xs text-muted">{t("planNotCalculated")}</p>
            <NamePicker
              conversationId={conversationId}
              messageId={message.id}
              choices={plan.choices}
            />
          </div>
        ) : plan.state === "awaiting" ? (
          <div className="flex flex-col gap-2 border-t border-line pt-3">
            <p className="text-xs text-muted">{t("planNotCalculated")}</p>
            <ActionForm
              action={confirmPlan}
              hidden={{ conversationId, messageId: message.id }}
              submitLabel={t("runPlan")}
            />
          </div>
        ) : (
          <p className="border-t border-line pt-3 text-xs text-muted">
            {t(plan.state === "run" ? "planRunNote" : "planSkippedNote")}
          </p>
        )}
      </Card>
    );
  }

  const explanation = answer.explanation;
  const overall = resultsHeading(answer.verification_status);
  return (
    <Card className="flex min-w-0 flex-col gap-4">
      {answer.status === "no_result" && <p className="text-sm">{t("noResult")}</p>}

      {answer.plan && (
        <details>
          <summary className="cursor-pointer text-sm text-brand-700">{t("howPlanned")}</summary>
          <div className="mt-3">
            <PlanView plan={answer.plan} />
          </div>
        </details>
      )}

      {answer.steps.length > 0 && (
        <section className="flex flex-col gap-3">
          <div>
            <h3 className="flex flex-wrap items-center gap-2 text-sm font-semibold">
              {v(`heading_${overall}`)} <VerificationBadge status={overall} />
            </h3>
            <p className="text-xs text-muted">
              {v(`note_${overall}`)}
              {overall !== "failed" && answer.steps.some((step) => step.counted) && (
                <> {t("countedHint")}</>
              )}
            </p>
          </div>
          {answer.steps.map((step, index) => (
            <div key={index} className="flex min-w-0 flex-col gap-2 rounded-lg border border-line p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-medium break-words">{step.title || t("step")}</h4>
                {step.run_id && (
                  <Link href={`/history/${step.run_id}`} className="text-xs text-brand-700 underline">
                    {t("historyLink")}
                  </Link>
                )}
              </div>
              {step.status === "failed" ? (
                <p role="status" className="text-sm text-red-700">
                  {t("stepFailed")}{" "}
                  {step.error_code && ISSUES.includes(step.error_code)
                    ? t(`issue_${step.error_code}` as "issue_no_data")
                    : t("failed_other", { code: step.error_code ?? "-" })}
                </p>
              ) : (
                <>
                  {step.counted ? (
                    <CountedLine counted={step.counted} />
                  ) : (
                    step.columns.length > 0 && ( // an older answer
                      <p className="text-xs text-muted break-words">
                        {t("columnsUsed")}: {step.columns.join(", ")}
                      </p>
                    )
                  )}
                  <NameNotes names={step.names} />
                  {step.empty && (
                    <p role="status" className="text-sm text-amber-800">
                      {t("emptyResult")}
                    </p>
                  )}
                  {typeof step.result?.rows_used === "number" && (
                    <p className="text-xs text-muted">
                      {t("rowsUsed", { count: step.result.rows_used })}
                    </p>
                  )}
                  <div className="flex flex-wrap items-center gap-2">
                    <VerificationBadge status={step.verification?.status ?? "unverified"} />
                    {!step.verification && <span className="text-xs text-muted">{v("olderAnswer")}</span>}
                  </div>
                  {step.verification?.status === "failed" ? (
                    <p role="alert" className="text-sm text-red-700">
                      {v("stepFailedHidden")}
                    </p>
                  ) : (
                    <>
                      <AverageNotes data={step.result?.data} />
                      <details open={answer.steps.length === 1 && !explanation}>
                        <summary className="cursor-pointer text-sm text-brand-700">{t("details")}</summary>
                        <div className="mt-2">
                          <ResultTable data={step.result?.data} />
                        </div>
                      </details>
                    </>
                  )}
                  <details open={step.verification?.status === "failed"}>
                    <summary className="cursor-pointer text-sm text-brand-700">{v("details")}</summary>
                    <div className="mt-2">
                      <VerificationDetails verification={step.verification} />
                    </div>
                  </details>
                </>
              )}
            </div>
          ))}
        </section>
      )}

      {explanation ? (
        <section className="flex flex-col gap-3 border-t border-line pt-4">
          <div>
            <h3 className="text-sm font-semibold">{t("interpretation")}</h3>
            <p className="text-xs text-muted">{t("interpretationNote")}</p>
          </div>
          <p className="text-sm break-words whitespace-pre-wrap">{explanation.answer}</p>
          {explanation.method && (
            <p className="text-sm break-words">
              <strong className="font-medium">{t("method")}:</strong> {explanation.method}
            </p>
          )}
          {(explanation.domain_notes?.length ?? 0) > 0 && (
            <div className="rounded-lg border border-line bg-canvas p-3 text-sm">
              <strong className="font-medium">{t("domainNotes")}</strong>
              <p className="text-xs text-muted">{t("domainNotesNote")}</p>
              <ul className="mt-2 flex flex-col gap-2 break-words">
                {explanation.domain_notes?.map((note) => (
                  <li key={note.text}>
                    {note.text}{" "}
                    <span className="block text-xs text-muted">
                      {t("domainSource", {
                        title: note.source.title,
                        n: note.source.version_no,
                        source: note.source.source_name ?? t("domainSourceUnknown"),
                      })}
                      {note.source.source_url?.startsWith("https://") && (
                        <>
                          {" · "}
                          <a
                            href={note.source.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-brand-700 underline"
                          >
                            {note.source.source_url}
                          </a>
                        </>
                      )}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {explanation.assumptions.length > 0 && (
            <div className="text-sm">
              <strong className="font-medium">{t("assumptions")}</strong>
              <ul className="mt-1 list-disc pl-5 break-words">
                {explanation.assumptions.map((a) => (
                  <li key={a}>{a}</li>
                ))}
              </ul>
            </div>
          )}
        </section>
      ) : (
        answer.steps.some((s) => s.status === "succeeded") && (
          <p className="border-t border-line pt-3 text-xs text-muted">
            {t(
              answer.explanation_state === "withheld"
                ? "withheld"
                : answer.explanation_state === "unavailable"
                  ? "unavailable"
                  : answer.explanation_state === "blocked"
                    ? "blocked"
                    : "off",
            )}
          </p>
        )
      )}

      {latest && explanation && (
        <FollowUps conversationId={conversationId} questions={explanation.follow_ups} />
      )}
    </Card>
  );
}
