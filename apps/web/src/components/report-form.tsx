"use client";

import { useTranslations } from "next-intl";
import { useActionState, useState } from "react";

import { createReport } from "@/actions/reports";
import type { SalesColumnsGuess } from "@dataanalix/shared-types";

import { buttonClass } from "./button";
import { LocalizedForm } from "./localized-form";

const ROLES = ["date", "amount", "product", "category", "location", "quantity"] as const;
const control =
  "w-full rounded-lg border border-field bg-surface px-3 py-2 text-base font-normal text-ink " +
  "focus:border-brand-600 focus:outline-2 focus:outline-brand-600/30";

type Props = { datasetId: string; guess: SalesColumnsGuess; defaultLanguage: "en" | "uz" };

/** Makes a sales report. The columns are shown as chosen from their names, and can be changed. */
export function ReportForm({ datasetId, guess, defaultLanguage }: Props) {
  const t = useTranslations("reports");
  const te = useTranslations("errors");
  const [state, submit, pending] = useActionState(createReport, {});
  const [changed, setChanged] = useState(false);
  const detected = guess.detected ?? {};
  const noAmount = detected.amount == null;

  return (
    <LocalizedForm action={submit} className="flex max-w-2xl flex-col gap-5">
      <input type="hidden" name="datasetId" value={datasetId} />
      <input type="hidden" name="changed" value={changed ? "yes" : "no"} />

      <label className="flex flex-col gap-1.5 text-sm font-medium">
        {t("titleField")}
        <input
          name="title"
          maxLength={120}
          defaultValue={state.values?.title}
          className={control}
        />
        <span className="font-normal text-muted">{t("titleHint")}</span>
      </label>

      <label className="flex flex-col gap-1.5 text-sm font-medium">
        {t("language")}
        <select name="language" defaultValue={defaultLanguage} className={control}>
          <option value="en">{t("languageEn")}</option>
          <option value="uz">{t("languageUz")}</option>
        </select>
      </label>

      <fieldset className="flex flex-col gap-3 rounded-card border border-line p-4">
        <legend className="px-1 text-sm font-medium">{t("columns")}</legend>
        <p className="text-sm text-muted">{t("columnsIntro")}</p>
        {guess.amount_is_price && <p className="text-sm text-amber-800">{t("priceNote")}</p>}
        <div className="grid gap-3 sm:grid-cols-2">
          {ROLES.map((role) => {
            const current = detected[role];
            return (
              <label key={role} className="flex flex-col gap-1.5 text-sm font-medium">
                {t(`role_${role}`)}
                <select
                  name={`col_${role}`}
                  defaultValue={current == null ? "none" : String(current)}
                  onChange={() => setChanged(true)}
                  className={control}
                >
                  <option value="none">{t("columnsNone")}</option>
                  {guess.columns.map((column) => (
                    <option key={column.index} value={column.index}>
                      {column.name} ({column.type})
                    </option>
                  ))}
                </select>
              </label>
            );
          })}
        </div>
      </fieldset>

      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" name="includeAi" className="mt-1" />
        <span>
          <span className="font-medium">{t("includeAi")}</span>
          <span className="block text-muted">{t("includeAiHint")}</span>
        </span>
      </label>
      {state.error === "reportSensitiveColumn" && (
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" name="allowSensitive" className="mt-1" />
          <span className="font-medium">{t("allowSensitive")}</span>
        </label>
      )}

      {noAmount && !changed && (
        <p role="status" className="text-sm text-amber-800">
          {t("noAmount")}
        </p>
      )}
      {state.error && (
        <p role="alert" className="text-sm text-red-700">
          {te(state.error, { max: 120, min: 8 })}
        </p>
      )}
      {pending && (
        <p role="status" className="text-sm text-muted">
          {t("making")}
        </p>
      )}
      <button type="submit" disabled={pending} className={`${buttonClass("primary")} self-start`}>
        {t("make")}
      </button>
    </LocalizedForm>
  );
}
