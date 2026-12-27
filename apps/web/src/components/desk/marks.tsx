import type { ReactNode } from "react";

import { Icon } from "@/components/icons";
import { NOTHING } from "@/lib/format";
import type { Dashboard, DashboardPanel, DashboardRow } from "@dataanalix/shared-types";

import type { DeskWords } from "./words";

/** A titled pane. The heading is what an owner would call it, not the name of the column. */
export function Pane({
  title,
  note,
  tools,
  children,
  className = "",
}: {
  title: string;
  note?: string | null;
  tools?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`glass flex w-full min-w-0 flex-col gap-4 rounded-card p-5 sm:p-6 ${className}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-lg font-semibold tracking-tight break-words">{title}</h2>
          {note && <p className="text-sm text-muted">{note}</p>}
        </div>
        {tools}
      </div>
      {children}
    </section>
  );
}

/** Values as lying bars, each with its name and number: nothing has to be guessed from an axis. */
export function Bars({
  rows,
  words,
  onPick,
  write = words.number,
}: {
  rows: DashboardRow[];
  words: DeskWords;
  onPick?: (label: string | null) => void;
  write?: (value: number) => string;
}) {
  const most = Math.max(...rows.map((row) => Math.abs(row.value ?? 0)), 0) || 1;
  return (
    <ul className="flex flex-col gap-1">
      {rows.map((row, n) => {
        const inside = (
          <>
            <span className="flex items-baseline justify-between gap-3">
              <span className="min-w-0 truncate font-medium">{words.name(row.label)}</span>
              <span className="figure shrink-0 font-semibold">
                {row.value == null ? NOTHING : write(row.value)}
                {row.share != null && (
                  <span className="ml-2 inline-block w-11 text-right font-normal text-muted">
                    {words.percent(row.share)}
                  </span>
                )}
              </span>
            </span>
            <span className="block h-2 overflow-hidden rounded-full bg-mark-soft">
              <span
                className={`block h-full rounded-full ${(row.value ?? 0) < 0 ? "bg-bad" : "bg-mark"}`}
                style={{ width: `${Math.max((Math.abs(row.value ?? 0) / most) * 100, 0.6)}%` }}
              />
            </span>
          </>
        );
        const look = "flex w-full flex-col gap-1.5 rounded-lg px-2 py-2 text-left";
        return (
          <li key={`${n}-${row.label}`}>
            {onPick ? (
              <button
                type="button"
                className={`${look} -mx-0 hover:bg-canvas`}
                onClick={() => onPick(row.label ?? null)}
              >
                {inside}
              </button>
            ) : (
              <span className={look}>{inside}</span>
            )}
          </li>
        );
      })}
    </ul>
  );
}

/** Seven columns, one for each day of the week; the best one is filled. */
export function Weekdays({ rows, words }: { rows: DashboardRow[]; words: DeskWords }) {
  const most = Math.max(...rows.map((row) => row.value ?? 0), 0) || 1;
  const best = rows.reduce((a, b) => ((b.value ?? 0) > (a.value ?? 0) ? b : a), rows[0]);
  return (
    <ul className="grid min-h-52 grow grid-cols-7 gap-1.5 sm:gap-2.5">
      {rows.map((row) => {
        const share = (row.value ?? 0) / most;
        return (
          <li
            key={row.weekday}
            className="flex min-w-0 flex-col items-center gap-1.5"
            title={`${words.weekday(row.weekday!)}: ${words.number(row.value ?? 0)}`}
          >
            {/* The room above a column and the column share the height, whatever it is. */}
            <span className="basis-0" style={{ flexGrow: 1 - share }} />
            <span className={`figure text-center text-[0.72rem] leading-tight sm:whitespace-nowrap ${row === best ? "font-semibold" : "text-muted"}`}>
              {/* On a phone "713 ming" is wider than its column: the word goes under the number. */}
              {words.short(row.value ?? 0)}
            </span>
            <span
              className={`w-full max-w-11 basis-0 rounded-md ${row === best ? "bg-mark" : "bg-mark-soft"}`}
              style={{ flexGrow: Math.max(share, 0.03) }}
            />
            <span className={`text-xs ${row === best ? "font-semibold" : "text-muted"}`}>
              <span aria-hidden="true">{words.weekdayShort(row.weekday!)}</span>
              <span className="sr-only">{words.weekday(row.weekday!)}</span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function Change({ percent, words }: { percent: number; words: DeskWords }) {
  const way = Math.abs(percent) < 1 ? "same" : percent > 0 ? "up" : "down";
  const tone = { up: "text-good", down: "text-bad", same: "text-muted" }[way];
  return (
    <span className={`figure inline-flex items-center gap-1 font-semibold whitespace-nowrap ${tone}`}>
      <Icon name={way} className="size-4" />
      <span className="sr-only">{way === "down" ? "−" : way === "up" ? "+" : ""}</span>
      {words.percent(percent)}
    </span>
  );
}

function MoverList({ title, rows, words }: { title: string; rows: DashboardRow[]; words: DeskWords }) {
  if (!rows.length) return null;
  return (
    <div className="min-w-0">
      <h3 className="mb-1 text-sm font-medium text-muted">{title}</h3>
      <ul className="divide-y divide-line">
        {rows.map((row) => (
          <li key={row.label} className="flex items-center justify-between gap-3 py-2">
            <span className="min-w-0">
              <span className="block truncate font-medium">{words.name(row.label)}</span>
              <span className="figure block text-xs text-muted">
                {words.t("wasNow", {
                  before: words.short(row.before ?? 0),
                  now: words.short(row.value ?? 0),
                })}
              </span>
            </span>
            <Change percent={row.percent ?? 0} words={words} />
          </li>
        ))}
      </ul>
    </div>
  );
}

export function Movers({ panel, words, most = 5 }: { panel: DashboardPanel; words: DeskWords; most?: number }) {
  const [up, down] = [panel.up ?? [], panel.down ?? []];
  return (
    <div className={`grid gap-5 ${up.length && down.length ? "sm:grid-cols-2" : ""}`}>
      <MoverList title={words.t("rising")} rows={up.slice(0, most)} words={words} />
      <MoverList title={words.t("falling")} rows={down.slice(0, most)} words={words} />
    </div>
  );
}

export function Asleep({ rows, words }: { rows: DashboardRow[]; words: DeskWords }) {
  return (
    <ul className="divide-y divide-line">
      {rows.map((row) => (
        <li key={row.label} className="flex items-center justify-between gap-3 py-2">
          <span className="min-w-0 truncate font-medium">{words.name(row.label)}</span>
          <span className="figure shrink-0 text-muted">
            {words.t("wasBefore", { value: words.number(row.value ?? 0) })}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** The same numbers as a table, with everything else that is known about each line. */
export function RowsTable({
  rows,
  words,
  first,
  measure,
}: {
  rows: DashboardRow[];
  words: DeskWords;
  first: string;
  measure: Dashboard["measure"];
}) {
  const t = words.t;
  const named = (row: DashboardRow) =>
    row.weekday != null ? words.weekday(row.weekday) : words.name(row.label);
  const columns = (
    [
      [
        "value",
        t(measure === "money" ? "head_value" : measure === "pieces" ? "head_quantity" : "head_rows"),
        words.number,
      ],
      ["share", t("head_share"), words.percent],
      ["before", t("head_before"), words.number],
      ["percent", t("head_change"), (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${words.percent(v)}`],
      ["quantity", t("head_quantity"), words.number],
      ["profit", t("head_profit"), words.number],
      ["receipts", t("card_receipts"), words.number],
      ["rows", t("head_rows"), words.number],
    ] as [keyof DashboardRow, string, (value: number) => string][]
  )
    .filter(([key]) => rows.some((row) => row[key] != null))
    .filter(([key]) => measure !== "count" || key !== "rows");
  return (
    <div className="max-h-96 overflow-auto rounded-lg border border-line">
      <table className="figure w-full text-left text-sm">
        <thead className="sticky top-0 bg-canvas">
          <tr>
            <th scope="col" className="px-3 py-2 font-semibold">
              {first}
            </th>
            {columns.map(([key, title]) => (
              <th key={key} scope="col" className="px-3 py-2 text-right font-semibold whitespace-nowrap">
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, n) => (
            <tr key={n} className="border-t border-line">
              <th scope="row" className="max-w-56 truncate px-3 py-2 font-medium">
                {named(row)}
              </th>
              {columns.map(([key, , write]) => (
                <td key={key} className="px-3 py-2 text-right whitespace-nowrap">
                  {row[key] == null ? NOTHING : write(Number(row[key]))}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
