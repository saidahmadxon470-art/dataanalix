"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";

import { askAnalyst } from "@/actions/analyst";

/** Suggested next questions: each button asks one in the same conversation. */
export function FollowUps({
  conversationId,
  questions,
}: {
  conversationId: string;
  questions: string[];
}) {
  const t = useTranslations("analyst");
  const errors = useTranslations("errors");
  const [state, submit, pending] = useActionState(askAnalyst, {});
  if (questions.length === 0) return null;
  return (
    <form action={submit} className="flex flex-col gap-2 border-t border-line pt-4">
      <input type="hidden" name="conversationId" value={conversationId} />
      <p className="text-sm text-muted">{t("followUps")}</p>
      <div className="flex flex-wrap gap-2">
        {questions.map((question) => (
          <button
            key={question}
            name="question"
            value={question}
            disabled={pending}
            className="min-h-10 rounded-full border border-line bg-surface px-4 py-1.5 text-left text-sm font-medium enabled:hover:bg-solid disabled:opacity-60"
          >
            {question}
          </button>
        ))}
      </div>
      {pending && (
        <p role="status" className="text-sm text-muted">
          {t("analysing")}
        </p>
      )}
      {state.error && !pending && (
        <p role="alert" className="text-sm text-red-700">
          {errors(state.error)}
        </p>
      )}
    </form>
  );
}
