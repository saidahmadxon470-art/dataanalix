"use client";

import { useTranslations } from "next-intl";
import { useActionState, type KeyboardEvent } from "react";

import { askAnalyst } from "@/actions/analyst";

import { buttonClass, fieldClass } from "./button";
import { Icon } from "./icons";
import { LocalizedForm } from "./localized-form";

type Props = {
  disabled?: boolean;
} & (
  | { conversationId: string }
  /** A new conversation is about one of these; `selected` is the one that is shown first. */
  | { datasets: { id: string; label: string }[]; selected: string; examples: string[] }
);

/** Enter sends, as in every messenger; Shift and Enter begin a new line. */
function sendOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
  if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
  event.preventDefault();
  event.currentTarget.form?.requestSubmit();
}

/** What only a specialist wants: one small button, not a line of its own. */
function Options({ disabled, review }: { disabled: boolean; review: boolean }) {
  const t = useTranslations("analyst");
  return (
    <details className="group relative shrink-0" open={review}>
      <summary
        aria-label={t("options")}
        title={t("options")}
        className="flex size-11 cursor-pointer list-none items-center justify-center rounded-full text-muted hover:bg-canvas hover:text-ink [&::-webkit-details-marker]:hidden"
      >
        <Icon name="settings" />
      </summary>
      <label className="absolute bottom-full left-0 z-20 mb-3 flex w-72 max-w-[80vw] cursor-pointer items-start gap-2.5 rounded-card border border-line bg-solid p-4 text-sm shadow-xl">
        <input
          type="checkbox"
          name="review"
          disabled={disabled}
          defaultChecked={review}
          className="mt-1 size-4 shrink-0 accent-brand-600"
        />
        <span>
          <span className="font-medium">{t("reviewFirst")}</span>
          <span className="block text-muted">{t("reviewFirstNote")}</span>
        </span>
      </label>
    </details>
  );
}

/**
 * The question box. While the API works the form is locked and says so; if the request fails
 * nothing was saved, all that was filled in stays, and the same button sends it again.
 */
export function AnalystAsk({ disabled = false, ...about }: Props) {
  const t = useTranslations("analyst");
  const errors = useTranslations("errors");
  const [state, submit, pending] = useActionState(askAnalyst, {});
  const fresh = "datasets" in about;
  const dataset = state.values?.datasetId || (fresh ? about.selected : "");

  return (
    <LocalizedForm action={submit} className="flex min-w-0 flex-col gap-3">
      {fresh ? (
        <label className="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-sm font-medium">
          {t("dataset")}
          <select
            key={dataset}
            name="datasetId"
            required
            defaultValue={dataset}
            className={`${fieldClass} !w-auto max-w-full min-w-0 grow sm:max-w-md`}
          >
            <option value="" disabled>
              {t("choose")}
            </option>
            {about.datasets.map(({ id, label }) => (
              <option key={id} value={id}>
                {label}
              </option>
            ))}
          </select>
        </label>
      ) : (
        <input type="hidden" name="conversationId" value={about.conversationId} />
      )}
      <div className="flex items-end gap-2 rounded-[1.65rem] border border-field bg-solid p-1.5 focus-within:border-brand-600 focus-within:outline-2 focus-within:outline-brand-600/40">
        <Options disabled={disabled} review={state.values?.review === "on"} />
        <textarea
          name="question"
          required
          rows={fresh ? 2 : 1}
          maxLength={1000}
          readOnly={pending}
          disabled={disabled}
          defaultValue={state.values?.question}
          aria-label={t("question")}
          placeholder={t("questionHint")}
          enterKeyHint="send"
          onKeyDown={sendOnEnter}
          className="field-sizing-content max-h-48 min-h-11 w-full resize-none bg-transparent px-1.5 py-2.5 text-base text-ink outline-none"
        />
        <button
          type="submit"
          disabled={pending || disabled}
          className={buttonClass("primary", "shrink-0 !px-3.5 sm:!px-5")}
        >
          <Icon name="send" className="size-5" />
          <span className="sr-only sm:not-sr-only">
            {pending ? t("analysing") : state.error ? t("retry") : t("send")}
          </span>
        </button>
      </div>
      {pending ? (
        <p role="status" className="flex items-center gap-2 px-1 text-sm text-muted">
          <span className="size-2.5 animate-pulse rounded-full bg-brand-600 motion-reduce:animate-none" />
          <span>
            <strong className="font-semibold text-ink">{t("analysing")}</strong> {t("analysingNote")}
          </span>
        </p>
      ) : (
        state.error && (
          <div role="alert" className="px-1 text-sm">
            <p className="text-red-700">{errors(state.error)}</p>
            <p className="text-muted">{t("retryNote")}</p>
          </div>
        )
      )}
      {fresh && !pending && (
        <div className="flex flex-wrap gap-2" role="group" aria-label={t("examples")}>
          {about.examples.map((example) => (
            <button
              key={example}
              type="button"
              disabled={disabled}
              onClick={(event) => {
                const { form } = event.currentTarget;
                const box = form?.elements.namedItem("question") as HTMLTextAreaElement | null;
                if (!form || !box) return;
                box.value = example;
                form.requestSubmit();
              }}
              className="min-h-10 rounded-full border border-line bg-surface px-4 py-1.5 text-left text-sm font-medium enabled:hover:bg-solid disabled:opacity-55"
            >
              {example}
            </button>
          ))}
        </div>
      )}
    </LocalizedForm>
  );
}
