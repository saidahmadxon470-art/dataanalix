"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";

import { fieldClass } from "./button";
import { useDeskWords } from "./desk/words";

export type Days = { first: string; last: string };
type Choice = { value: string; label: string } & Partial<Days>;

const MONTHS = 12;
const DAY = 86_400_000;

const iso = (time: number) => new Date(time).toISOString().slice(0, 10);

/** The months a file has, the newest first, each from its first day to its last one. */
export function monthsOf({ first, last }: Days): ({ month: string } & Days)[] {
  const found = [];
  let [year, number] = last.split("-").map(Number);
  while (found.length < MONTHS) {
    const month = `${year}-${String(number).padStart(2, "0")}`;
    if (month < first.slice(0, 7)) break;
    found.push({ month, first: `${month}-01`, last: iso(Date.UTC(year, number, 0)) });
    [year, number] = number === 1 ? [year - 1, 12] : [year, number - 1];
  }
  return found;
}

/**
 * "For which days?": the whole file, one of its months, its last week or month, or own dates.
 * Two hidden fields carry the days; without them the report is about the whole file.
 */
export function ReportDays({ known, asked }: { known: Days | null; asked: Partial<Days> }) {
  const t = useTranslations("reports");
  const words = useDeskWords();
  const months = known ? monthsOf(known) : [];
  const length = known ? (Date.parse(known.last) - Date.parse(known.first)) / DAY + 1 : 0;
  const choices: Choice[] = [
    { value: "all", label: known ? t("daysAllFrom", { days: words.range(known) }) : t("daysAll") },
    ...(months.length > 1 ? months : []).map((month) => ({
      ...month,
      value: month.month,
      label: words.point(month.month, "month"),
    })),
    ...[7, 30]
      .filter((count) => count < length)
      .map((count) => ({
        value: `last${count}`,
        label: t("daysLast", { count }),
        first: iso(Date.parse(known!.last) - (count - 1) * DAY),
        last: known!.last,
      })),
    { value: "own", label: t("daysOwn") },
  ];
  const [value, setValue] = useState(() => {
    if (!asked.first && !asked.last) return "all";
    const same = choices.find((c) => c.first === asked.first && c.last === asked.last);
    return same?.value ?? "own";
  });
  const [own, setOwn] = useState({ first: "", last: "", ...known, ...asked });
  const now = choices.find((choice) => choice.value === value) ?? choices[0];

  return (
    <div className="flex flex-col gap-4">
      <label className="flex flex-col gap-1.5 text-sm font-medium">
        {t("days")}
        <select value={now.value} onChange={(event) => setValue(event.target.value)} className={fieldClass}>
          {choices.map((choice) => (
            <option key={choice.value} value={choice.value}>
              {choice.label}
            </option>
          ))}
        </select>
      </label>
      {now.value === "own" ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {(["first", "last"] as const).map((end) => (
            <label key={end} className="flex flex-col gap-1.5 text-sm font-medium">
              {t(end === "first" ? "daysFrom" : "daysTo")}
              <input
                type="date"
                name={end}
                required
                min={end === "last" ? own.first || known?.first : known?.first}
                max={known?.last}
                value={own[end]}
                onChange={(event) => setOwn({ ...own, [end]: event.target.value })}
                className={fieldClass}
              />
            </label>
          ))}
        </div>
      ) : (
        now.first && (
          <>
            <input type="hidden" name="first" value={now.first} />
            <input type="hidden" name="last" value={now.last} />
          </>
        )
      )}
      {now.value !== "all" && <p className="text-sm text-muted">{t("daysHint")}</p>}
    </div>
  );
}
