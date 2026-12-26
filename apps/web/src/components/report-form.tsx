"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useActionState, useState, useTransition } from "react";

import { createReport } from "@/actions/reports";
import type { SalesColumnsGuess } from "@dataanalix/shared-types";

import { buttonClass } from "./button";
import { LocalizedForm } from "./localized-form";
import { ReadingNotes } from "./reading-notes";

const ROLES = ["date", "amount", "product", "category", "location", "quantity"] as const;
type Role = (typeof ROLES)[number];
const control =
  "w-full rounded-lg border border-field bg-surface px-3 py-2 text-base font-normal text-ink " +
  "focus:border-brand-600 focus:outline-2 focus:outline-brand-600/30";

type SourceProps = {
  guess: SalesColumnsGuess;
  /** Whether the user picked this sheet; otherwise it is only the likeliest one. */
  sheetChosen: boolean;
};
type Props = SourceProps & { datasetId: string; defaultLanguage: "en" | "uz" };

/** Makes a sales report. What it would be made from is shown first, and can be changed. */
export function ReportForm({ datasetId, guess, sheetChosen, defaultLanguage }: Props) {
  const t = useTranslations("reports");
  const te = useTranslations("errors");
  const [state, submit, pending] = useActionState(createReport, {});
  const language = state.values?.language ?? defaultLanguage;

  return (
    <LocalizedForm action={submit} className="flex max-w-2xl flex-col gap-5">
      <input type="hidden" name="datasetId" value={datasetId} />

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
        <select key={language} name="language" defaultValue={language} className={control}>
          <option value="en">{t("languageEn")}</option>
          <option value="uz">{t("languageUz")}</option>
        </select>
      </label>

      <Source key={guess.sheet} guess={guess} sheetChosen={sheetChosen} />

      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          name="includeAi"
          defaultChecked={state.values?.includeAi === "on"}
          className="mt-1"
        />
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

/** The sheet and the columns the report is about, and how they were read. */
function Source({ guess, sheetChosen }: SourceProps) {
  const t = useTranslations("reports");
  const reading = useTranslations("reading");
  const preview = useTranslations("preview");
  const router = useRouter();
  const [switching, startSwitching] = useTransition();
  // Kept here, because the browser's own values are reset after each attempt to send the form.
  const [chosen, setChosen] = useState<Partial<Record<Role, string>>>({});
  const [confirmed, setConfirmed] = useState(false);

  const detected = guess.detected ?? {};
  const value = (role: Role) =>
    chosen[role] ?? (detected[role] == null ? "none" : String(detected[role]));
  const changed = Object.keys(chosen).length > 0;
  const unsure = (guess.unsure ?? []).filter((role) => !(role in chosen));
  const notes = guess.notes ?? [];
  const sheets = guess.sheets ?? [];
  const doubtful = unsure.length > 0 || notes.some((note) => !note.sure);
  const columnName = (index: number) =>
    guess.columns?.[index]?.name || preview("unnamed", { number: index + 1 });

  return (
    <>
      <input type="hidden" name="changed" value={changed ? "yes" : "no"} />
      <input type="hidden" name="sheet" value={changed || sheetChosen ? guess.sheet : ""} />
      <fieldset className="flex flex-col gap-3 rounded-card border border-line p-4">
        <legend className="px-1 text-sm font-medium">{t("columns")}</legend>
        {sheets.length > 1 && (
          <label className="flex flex-col gap-1.5 text-sm font-medium">
            {t("sheet")}
            <select
              value={guess.sheet}
              disabled={switching}
              onChange={(event) => {
                const next = event.target.value;
                startSwitching(() => router.replace(`?sheet=${next}`, { scroll: false }));
              }}
              className={control}
            >
              {sheets.map((sheet) => (
                <option key={sheet.index} value={sheet.index}>
                  {sheet.name}
                </option>
              ))}
            </select>
          </label>
        )}
        <p className="text-sm text-muted">{t("columnsIntro")}</p>
        {guess.amount_is_price && value("amount") === String(detected.amount) && (
          <p className="text-sm text-amber-800">{t("priceNote")}</p>
        )}
        <div className="grid gap-3 sm:grid-cols-2">
          {ROLES.map((role) => (
            <label key={role} className="flex flex-col gap-1.5 text-sm font-medium">
              {t(`role_${role}`)}
              <select
                name={`col_${role}`}
                value={value(role)}
                onChange={(event) => setChosen({ ...chosen, [role]: event.target.value })}
                className={control}
              >
                <option value="none">{t("columnsNone")}</option>
                {guess.columns?.map((column) => (
                  <option key={column.index} value={column.index}>
                    {columnName(column.index)} ({preview(`types.${column.type as "text"}`)})
                  </option>
                ))}
              </select>
              {unsure.includes(role) && (
                <span className="font-normal text-amber-800">{t("columnUnsure")}</span>
              )}
            </label>
          ))}
        </div>
        {value("amount") === "none" && (
          <p role="status" className="text-sm text-amber-800">
            {t("noAmount")}
          </p>
        )}
      </fieldset>

      {notes.length > 0 && (
        <section className="flex flex-col gap-2 rounded-card border border-line p-4">
          <h2 className="text-sm font-medium">{reading("heading")}</h2>
          <ReadingNotes
            notes={notes}
            columnName={columnName}
            sheetName={sheets.find((sheet) => sheet.index === guess.sheet)?.name ?? ""}
          />
        </section>
      )}
      {doubtful && (
        <label className="flex items-start gap-2 text-sm">
          <input
            type="checkbox"
            name="confirmed"
            checked={confirmed}
            onChange={(event) => setConfirmed(event.target.checked)}
            className="mt-1"
          />
          <span>
            <span className="font-medium">{t("confirm")}</span>
            <span className="block text-muted">{t("confirmHint")}</span>
          </span>
        </label>
      )}
    </>
  );
}
