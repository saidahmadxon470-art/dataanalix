"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";

import type { AnalystNameChoice } from "@dataanalix/shared-types";

import { confirmPlan } from "@/actions/analyst";

import { buttonClass } from "./button";
import { LocalizedForm } from "./localized-form";

const OPTION =
  "min-h-10 max-w-full rounded-lg border border-line bg-canvas px-3 py-2 text-left text-sm " +
  "break-words hover:border-brand-600";

/**
 * A name in the question is not in the table: the names that are, to pick from. One question is
 * answered with one press. Several are answered together, and none is chosen for the person.
 */
export function NamePicker({
  conversationId,
  messageId,
  choices,
}: {
  conversationId: string;
  messageId: string;
  choices: AnalystNameChoice[];
}) {
  const t = useTranslations("analyst");
  const errors = useTranslations("errors");
  const [state, submit, pending] = useActionState(confirmPlan, {});
  const alone = choices.length === 1;
  return (
    <LocalizedForm action={submit} className="flex min-w-0 flex-col gap-4">
      <input type="hidden" name="conversationId" value={conversationId} />
      <input type="hidden" name="messageId" value={messageId} />
      {choices.map((choice, n) => (
        <fieldset key={n} disabled={pending} className="flex min-w-0 flex-col gap-2">
          <legend className="mb-2 text-sm font-medium break-words">
            {t("nameMissing", { column: choice.column, written: choice.written })}
          </legend>
          <div className="flex flex-wrap gap-2">
            {choice.options.map((option, position) => {
              const label = option.every
                ? t("nameEvery", { label: option.label, count: option.count })
                : option.label;
              return alone ? (
                <button
                  key={position}
                  name="pick0"
                  value={position}
                  className={`${OPTION} disabled:opacity-60`}
                >
                  {label}
                </button>
              ) : (
                <label
                  key={position}
                  className={`${OPTION} flex cursor-pointer items-center gap-2 has-checked:border-brand-600`}
                >
                  <input
                    type="radio"
                    name={`pick${n}`}
                    value={position}
                    defaultChecked={state.values?.[`pick${n}`] === String(position)}
                    required
                    className="shrink-0 scroll-mt-32 accent-brand-600"
                  />
                  <span className="min-w-0 break-words">{label}</span>
                </label>
              );
            })}
          </div>
          {choice.more > 0 && (
            <p className="text-xs text-muted">{t("nameMore", { count: choice.more })}</p>
          )}
        </fieldset>
      ))}
      {alone ? (
        <p className="text-xs text-muted">{t("namePickNote")}</p>
      ) : (
        <button type="submit" disabled={pending} className={buttonClass("primary", "self-start")}>
          {t("calculate")}
        </button>
      )}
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
    </LocalizedForm>
  );
}
