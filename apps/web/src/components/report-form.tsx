"use client";

import { useRouter } from "next/navigation";
import { useFormatter, useTranslations } from "next-intl";
import { useActionState, useState, useTransition, type ComponentProps } from "react";

import { createReport } from "@/actions/reports";
import type { SalesColumnsGuess } from "@dataanalix/shared-types";

import { LOCALE_NAMES, LOCALES, type Locale } from "@/i18n/config";
import { query as addressQuery } from "@/lib/list-query";

import { buttonClass, fieldClass } from "./button";
import { Card } from "./card";
import { LocalizedForm } from "./localized-form";
import { ReadingNotes } from "./reading-notes";
import { ReportDays, type Days } from "./report-days";
import { Fold } from "./ui";

const ROLES = ["date", "amount", "product", "category", "location", "quantity"] as const;
type Role = (typeof ROLES)[number];

type SourceProps = {
  guess: SalesColumnsGuess;
  /** The days the address asks for: those that the desk showed. */
  asked: Partial<Days>;
  /** Whether the user picked this sheet; otherwise it is only the likeliest one. */
  sheetChosen: boolean;
};
type Props = SourceProps & { datasetId: string; defaultLanguage: Locale };

/**
 * Makes a sales report. One button is enough: the columns are found by the server. They are shown
 * openly only when it was not sure of them, and otherwise under a fold.
 */
export function ReportForm({ datasetId, guess, asked, sheetChosen, defaultLanguage }: Props) {
  const t = useTranslations("reports");
  const te = useTranslations("errors");
  const [state, submit, pending] = useActionState(createReport, {});
  const language = state.values?.language ?? defaultLanguage;

  return (
    <LocalizedForm action={submit} className="flex w-full max-w-2xl flex-col gap-4">
      <input type="hidden" name="datasetId" value={datasetId} />

      <Source key={guess.sheet} guess={guess} asked={asked} sheetChosen={sheetChosen} />

      <Card className="flex flex-col gap-5">
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t("language")}
          <select key={language} name="language" defaultValue={language} className={fieldClass}>
            {LOCALES.map((value) => (
              <option key={value} value={value}>
                {LOCALE_NAMES[value]}
              </option>
            ))}
          </select>
        </label>
        <Fold
          label={t("moreOptions")}
          open={Boolean(state.values?.title || state.values?.includeAi === "on")}
        >
          <div className="flex flex-col gap-5">
            <label className="flex flex-col gap-1.5 text-sm font-medium">
              {t("titleField")}
              <input
                name="title"
                maxLength={120}
                defaultValue={state.values?.title}
                className={fieldClass}
              />
              <span className="font-normal text-muted">{t("titleHint")}</span>
            </label>
            <Tick
              name="includeAi"
              label={t("includeAi")}
              hint={t("includeAiHint")}
              defaultChecked={state.values?.includeAi === "on"}
            />
          </div>
        </Fold>
        {state.error === "reportSensitiveColumn" && (
          <Tick name="allowSensitive" label={t("allowSensitive")} />
        )}
        {state.error && (
          <p role="alert" className="text-sm text-red-700">
            {te(state.error, { max: 120, min: 8 })}
          </p>
        )}
        <div className="flex flex-wrap items-center gap-3">
          <button type="submit" disabled={pending} className={buttonClass("primary")}>
            {t("make")}
          </button>
          {pending && (
            <p role="status" className="text-sm text-muted">
              {t("making")}
            </p>
          )}
        </div>
      </Card>
    </LocalizedForm>
  );
}

function Tick({
  label,
  hint,
  ...input
}: { label: string; hint?: string } & ComponentProps<"input">) {
  return (
    <label className="flex items-start gap-2.5 text-sm">
      <input type="checkbox" className="mt-1 size-4 shrink-0 accent-brand-600" {...input} />
      <span>
        <span className="font-medium">{label}</span>
        {hint && <span className="block text-muted">{hint}</span>}
      </span>
    </label>
  );
}

/** The days, the sheet and the columns the report is about, and how they were read. */
function Source({ guess, asked, sheetChosen }: SourceProps) {
  const t = useTranslations("reports");
  const reading = useTranslations("reading");
  const preview = useTranslations("preview");
  const format = useFormatter();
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

  const columns = (
    <div className="flex flex-col gap-4">
      {sheets.length > 1 && (
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t("sheet")}
          <select
            value={guess.sheet}
            disabled={switching}
            onChange={(event) => {
              const next = event.target.value;
              const address = addressQuery({ sheet: next, from: asked.first, to: asked.last });
              startSwitching(() => router.replace(address, { scroll: false }));
            }}
            className={fieldClass}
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
      <div className="grid gap-4 sm:grid-cols-2">
        {ROLES.map((role) => (
          <label key={role} className="flex flex-col gap-1.5 text-sm font-medium">
            {t(`role_${role}`)}
            <select
              name={`col_${role}`}
              value={value(role)}
              onChange={(event) => setChosen({ ...chosen, [role]: event.target.value })}
              className={fieldClass}
            >
              <option value="none">{t("columnsNone")}</option>
              {guess.columns?.map((column) => (
                <option key={column.index} value={column.index}>
                  {columnName(column.index)}
                </option>
              ))}
            </select>
            {unsure.includes(role) && (
              <span className="font-normal text-amber-800">{t("columnUnsure")}</span>
            )}
          </label>
        ))}
      </div>
      {notes.length > 0 && (
        <div className="flex flex-col gap-2">
          <h3 className="text-sm font-semibold">{reading("heading")}</h3>
          <ReadingNotes
            notes={notes}
            columnName={columnName}
            sheetName={sheets.find((sheet) => sheet.index === guess.sheet)?.name ?? ""}
          />
        </div>
      )}
    </div>
  );

  // The days are known for the column that was found, not for another one chosen instead of it.
  const known = value("date") === String(detected.date) ? (guess.days ?? null) : null;

  return (
    <>
      {value("date") !== "none" && (
        <Card>
          <ReportDays key={value("date")} known={known} asked={asked} />
        </Card>
      )}
      <Card className="flex flex-col gap-4">
        <input type="hidden" name="changed" value={changed ? "yes" : "no"} />
        <input type="hidden" name="sheet" value={changed || sheetChosen ? guess.sheet : ""} />
        {value("amount") === "none" && (
          <p role="status" className="text-amber-800">
            {t("noAmount")}
          </p>
        )}
        {doubtful || sheets.length > 1 ? (
          <>
            <h2 className="text-lg font-semibold">{t("columns")}</h2>
            {columns}
          </>
        ) : (
          <>
            <p>
              {t("columnsFound", {
                names: format.list(
                  ROLES.filter((role) => value(role) !== "none").map((role) => columnName(Number(value(role)))),
                  { type: "conjunction" },
                ),
              })}
            </p>
            <Fold label={t("columnsChange")} open={changed}>
              {columns}
            </Fold>
          </>
        )}
        {doubtful && (
          <Tick
            name="confirmed"
            label={t("confirm")}
            hint={t("confirmHint")}
            checked={confirmed}
            onChange={(event) => setConfirmed(event.target.checked)}
          />
        )}
      </Card>
    </>
  );
}
