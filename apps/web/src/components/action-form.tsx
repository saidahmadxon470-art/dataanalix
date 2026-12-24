"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";

import { MAX_NAME } from "@/lib/auth/validation";
import type { FormState } from "@/lib/form-state";

import { buttonClass } from "./button";
import { LocalizedForm } from "./localized-form";

export type Field = {
  name: string;
  label: string;
  type?: "text" | "select" | "textarea" | "code";
  autoComplete?: string;
  defaultValue?: string;
  maxLength?: number;
  hint?: string;
  optional?: boolean;
  options?: { value: string; label: string }[];
};

type Props = {
  action: (state: FormState, form: FormData) => Promise<FormState>;
  fields?: Field[];
  hidden?: Record<string, string>;
  submitLabel: string;
  variant?: "primary" | "secondary" | "danger";
};

const control =
  "w-full rounded-lg border border-field bg-surface px-3 py-2 text-base font-normal text-ink " +
  "focus:border-brand-600 focus:outline-2 focus:outline-brand-600/30";

export function ActionForm({
  action,
  fields = [],
  hidden = {},
  submitLabel,
  variant = "primary",
}: Props) {
  const [state, submit, pending] = useActionState(action, {});
  const t = useTranslations();

  return (
    <LocalizedForm action={submit} className="flex flex-col gap-4">
      {Object.entries(hidden).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      {fields.map((f) => {
        const value = state.values?.[f.name] ?? f.defaultValue;
        const shared = {
          name: f.name,
          defaultValue: value,
          required: !f.optional,
          maxLength: f.maxLength,
          className: control,
        };
        return (
          <label key={f.name} className="flex flex-col gap-1.5 text-sm font-medium">
            {f.label}
            {f.type === "select" ? (
              <select key={value} name={f.name} defaultValue={value} className={control}>
                {f.options?.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            ) : f.type === "textarea" ? (
              <textarea {...shared} rows={3} />
            ) : f.type === "code" ? (
              <input
                {...shared}
                inputMode="numeric"
                autoComplete="one-time-code"
                className={`${control} text-center !text-xl tracking-[0.3em] tabular-nums`}
              />
            ) : (
              <input {...shared} type="text" autoComplete={f.autoComplete} />
            )}
            {f.hint && <span className="font-normal text-muted">{f.hint}</span>}
          </label>
        );
      })}
      {state.error && (
        <p role="alert" className="text-sm text-red-700">
          {t(`errors.${state.error}`, { max: MAX_NAME })}
        </p>
      )}
      {state.message && (
        <p role="status" className="text-sm text-brand-700">
          {t(`messages.${state.message}`)}
        </p>
      )}
      <button type="submit" disabled={pending} className={buttonClass(variant)}>
        {submitLabel}
      </button>
    </LocalizedForm>
  );
}
