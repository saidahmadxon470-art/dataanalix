"use client";

import { useState } from "react";

import type { Dashboard, DashboardPanel } from "@dataanalix/shared-types";

import { Asleep, Bars, Movers, Pane, RowsTable, Weekdays } from "./marks";
import type { DeskWords } from "./words";

const TITLES = ["product", "category", "location", "payment", "seller", "customer"] as const;

/** The name of a list: by what it holds, or as the column is called in the file. */
export const titleOf = (panel: DashboardPanel, words: DeskWords) =>
  (TITLES as readonly string[]).includes(panel.id)
    ? words.t(`panel_${panel.id}` as "panel_product")
    : (panel.name ?? "");

/** Two views of the same numbers, one tap apart. */
export function Segments<T extends string>({
  label,
  options,
  value,
  onChange,
  small,
}: {
  label: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
  small?: boolean;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="flex max-w-full shrink-0 overflow-x-auto rounded-full border border-line bg-canvas p-1 [scrollbar-width:none]"
    >
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          onClick={() => onChange(option.value)}
          className={`rounded-full font-medium whitespace-nowrap text-muted hover:text-ink aria-pressed:bg-solid aria-pressed:text-ink aria-pressed:shadow-sm ${
            small ? "min-h-8 px-3 text-xs" : "min-h-9 px-2.5 text-[0.8125rem] sm:px-4 sm:text-sm"
          }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

/** A list of the desk with a switch between its picture and its table. */
export function ListPane({
  panel,
  words,
  measure,
  monthly = false,
  onPick,
  most,
  tables,
}: {
  panel: DashboardPanel;
  words: DeskWords;
  measure: Dashboard["measure"];
  monthly?: boolean;
  onPick?: (label: string | null) => void;
  most?: number;
  tables?: boolean;
}) {
  const [view, setView] = useState<"chart" | "table">("chart");
  const t = words.t;
  const special = { weekdays: "weekdays", movers: "movers", asleep: "asleep" }[panel.kind as string];
  const title = special ? t(`panel_${special}` as "panel_movers") : titleOf(panel, words);
  const rows = panel.kind === "movers" ? [...(panel.up ?? []), ...(panel.down ?? [])] : (panel.rows ?? []);
  const listed = most ? rows.slice(0, most) : rows;
  const count = panel.count ?? rows.length;
  const [late, early] = [panel.late, panel.early].map((time) => time && words.range(time, monthly));
  const note =
    special === "weekdays"
      ? t("panel_weekdaysNote")
      : special === "movers" && late && early
        ? t("panel_moversNote", { late, early })
        : special === "asleep" && late
          ? t("panel_asleepNote", { time: late })
          : null;
  return (
    <Pane
      title={title}
      note={note}
      tools={
        tables && (
          <Segments
            small
            label={title}
            value={view}
            onChange={setView}
            options={[
              { value: "chart", label: t("chart") },
              { value: "table", label: t("table") },
            ]}
          />
        )
      }
    >
      {view === "table" ? (
        <RowsTable
          rows={rows}
          words={words}
          measure={measure}
          first={special === "weekdays" ? t("head_day") : (panel.name ?? t("head_name"))}
        />
      ) : panel.kind === "weekdays" ? (
        <Weekdays rows={rows} words={words} />
      ) : panel.kind === "movers" ? (
        <Movers panel={panel} words={words} most={most} />
      ) : panel.kind === "asleep" ? (
        <Asleep rows={listed} words={words} />
      ) : (
        <Bars rows={listed} words={words} onPick={onPick} />
      )}
      {tables && panel.kind === "bars" && count > listed.length && (
        <p className="px-2 text-xs text-muted">{t("shown", { shown: listed.length, count })}</p>
      )}
    </Pane>
  );
}
