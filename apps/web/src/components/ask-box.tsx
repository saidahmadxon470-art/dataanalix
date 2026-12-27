"use client";

import { useTranslations } from "next-intl";
import { use, useActionState } from "react";

import { askAnalyst } from "@/actions/analyst";

import { buttonClass, fieldClass } from "./button";
import { OnDesk } from "./desk/sheet";
import { Icon } from "./icons";
import { LocalizedForm } from "./localized-form";

/** A question about the file on the desk; the answer opens on the assistant's page. */
export function AskBox({ datasetId }: { datasetId: string }) {
  const t = useTranslations("desk");
  const errors = useTranslations("errors");
  const analyst = useTranslations("analyst");
  const [state, submit, pending] = useActionState(askAnalyst, {});
  const { sheet, questions } = use(OnDesk);
  const about = (
    <>
      <input type="hidden" name="datasetId" value={datasetId} />
      {sheet !== null && <input type="hidden" name="sheet" value={sheet} />}
    </>
  );
  return (
    <section className="glass flex min-w-0 flex-col gap-3 rounded-card p-5 sm:p-6">
      <h2 className="flex items-center gap-2 text-lg font-semibold tracking-tight">
        <Icon name="analyst" className="size-6 text-brand-600" />
        {t("ask")}
      </h2>
      <LocalizedForm action={submit} className="flex gap-2">
        {about}
        <input
          name="question"
          required
          maxLength={1000}
          readOnly={pending}
          defaultValue={state.values?.question}
          aria-label={t("ask")}
          placeholder={t("askHint")}
          className={`${fieldClass} !rounded-full !px-4`}
        />
        <button
          type="submit"
          disabled={pending}
          aria-label={t("askSend")}
          className={buttonClass("primary", "!w-11 shrink-0 !px-0")}
        >
          <Icon name="send" />
        </button>
      </LocalizedForm>
      {pending ? (
        <p role="status" className="text-sm text-muted">
          {analyst("analysingNote")}
        </p>
      ) : state.error ? (
        <p role="alert" className="text-sm text-red-700">
          {errors(state.error)}
        </p>
      ) : (
        <form action={submit} className="flex flex-col items-start gap-1">
          {about}
          {questions.map((key) => (
            <button
              key={key}
              name="question"
              value={t(key)}
              className="min-h-9 rounded-md text-left text-sm font-medium text-brand-700 hover:underline"
            >
              {t(key)}
            </button>
          ))}
        </form>
      )}
    </section>
  );
}
