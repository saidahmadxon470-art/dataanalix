"use client";

import { useActionState } from "react";

import type { FormState } from "@/lib/form-state";

export type Field = {
  name: string;
  label: string;
  type?: "text" | "email" | "password" | "select";
  autoComplete?: string;
  defaultValue?: string;
  minLength?: number;
  maxLength?: number;
  hint?: string;
  options?: { value: string; label: string }[];
};

type Props = {
  action: (state: FormState, form: FormData) => Promise<FormState>;
  fields?: Field[];
  hidden?: Record<string, string>;
  submitLabel: string;
};

const control =
  "w-full rounded-md border border-zinc-300 bg-transparent px-3 py-2 text-base " +
  "focus:border-emerald-500 focus:outline-2 focus:outline-emerald-500/40 " +
  "dark:border-zinc-700 dark:[&>option]:bg-zinc-900";

export function ActionForm({ action, fields = [], hidden = {}, submitLabel }: Props) {
  const [state, submit, pending] = useActionState(action, {});

  return (
    <form action={submit} className="flex flex-col gap-4">
      {Object.entries(hidden).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      {fields.map((f) => {
        const value = state.values?.[f.name] ?? f.defaultValue;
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
            ) : (
              <input
                name={f.name}
                type={f.type ?? "text"}
                autoComplete={f.autoComplete}
                defaultValue={value}
                minLength={f.minLength}
                maxLength={f.maxLength}
                required
                className={control}
              />
            )}
            {f.hint && <span className="font-normal text-zinc-500">{f.hint}</span>}
          </label>
        );
      })}
      {state.error && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {state.error}
        </p>
      )}
      {state.message && (
        <p role="status" className="text-sm text-emerald-700 dark:text-emerald-400">
          {state.message}
        </p>
      )}
      <button
        type="submit"
        disabled={pending}
        className="rounded-md bg-zinc-900 px-4 py-2.5 font-medium text-white hover:bg-zinc-700 disabled:opacity-60 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-300"
      >
        {submitLabel}
      </button>
    </form>
  );
}
