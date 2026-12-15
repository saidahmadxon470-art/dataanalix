"use client";

import { useTranslations } from "next-intl";
import { useActionState, type ReactNode } from "react";

import { askAnalyst } from "@/actions/analyst";

import { buttonClass } from "./button";
import { LocalizedForm } from "./localized-form";

const control =
  "w-full rounded-lg border border-field bg-surface px-3 py-2 text-base font-normal text-ink " +
  "focus:border-brand-600 focus:outline-2 focus:outline-brand-600/30";

/**
 * The question box. While the API works the form is locked and says so; if the request fails
 * nothing was saved, the question stays in the box, and the same button sends it again.
 */
export function AnalystAsk({
  conversationId,
  disabled = false,
  children,
}: {
  conversationId?: string;
  disabled?: boolean;
  children?: ReactNode;
}) {
  const t = useTranslations("analyst");
  const errors = useTranslations("errors");
  const [state, submit, pending] = useActionState(askAnalyst, {});

  return (
    <LocalizedForm action={submit} className="flex flex-col gap-3">
      {conversationId && <input type="hidden" name="conversationId" value={conversationId} />}
      {children}
      <label className="flex flex-col gap-1.5 text-sm font-medium">
        {t("question")}
        <textarea
          name="question"
          required
          rows={3}
          maxLength={1000}
          readOnly={pending}
          disabled={disabled}
          defaultValue={state.values?.question}
          placeholder={t("questionHint")}
          className={control}
        />
      </label>
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" name="review" disabled={disabled} className="mt-1" />
        <span>
          <span className="font-medium">{t("reviewFirst")}</span>
          <span className="block text-xs text-muted">{t("reviewFirstNote")}</span>
        </span>
      </label>
      {state.error && !pending && (
        <div role="alert" className="flex flex-col gap-1 text-sm">
          <p className="text-red-700">{errors(state.error)}</p>
          <p className="text-muted">{t("retryNote")}</p>
        </div>
      )}
      {pending && (
        <p role="status" className="text-sm text-muted">
          <strong className="font-medium text-ink">{t("analysing")}</strong> {t("analysingNote")}
        </p>
      )}
      <div>
        <button type="submit" disabled={pending || disabled} className={buttonClass("primary")}>
          {pending ? t("analysing") : state.error ? t("retry") : t("send")}
        </button>
      </div>
    </LocalizedForm>
  );
}
