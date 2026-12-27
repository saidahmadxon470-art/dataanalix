import { useFormatter, useTranslations } from "next-intl";

import { NOTHING } from "@/lib/format";

import { Line } from "./desk/line";
import { Bars } from "./desk/marks";
import { useDeskWords } from "./desk/words";

/** The part of a stored report this screen draws (see services/api/app/reports/view.py). */
type Item = { label: string | null; value: number | null; share?: number | null };
type View =
  | { kind: "series"; points: { label: string | null; value: number | null }[]; total_points: number }
  | { kind: "ranking"; top: Item[]; bottom: Item[] }
  | {
      kind: "groups";
      rows: { key: (string | null)[]; values: (number | null)[]; shares?: (number | null)[] }[];
      group_count: number;
    }
  | { kind: "stats"; columns: { name: string; count?: number; sum?: number; mean?: number; median?: number }[] }
  | {
      kind: "before";
      first: string;
      last: string;
      value: number | null;
      now: number | null;
      percent: number | null;
    }
  | { kind: "average_day"; average: number; days: number }
  | { kind: "quality"; rows: number; duplicate_rows: number; duplicate_percent: number };

export type PreviewSection = { id: string; title: string; state: string; view?: View };

const ROWS = 8;
const PERIODS: [RegExp, string][] = [
  [/^\d{4}-\d{2}-\d{2}$/, "day"],
  [/^\d{4}-W\d{2}$/, "week"],
  [/^\d{4}-\d{2}$/, "month"],
  [/^\d{4}-Q\d$/, "quarter"],
  [/^\d{4}$/, "year"],
];

/**
 * A compact look at one section's numbers. The files hold the full tables.
 * `now` and `before`: the two stretches of time that a comparison is about, in words.
 */
export function ReportPreview({ view, now, before }: { view: View; now?: string; before?: string }) {
  const t = useTranslations("reports.preview");
  const format = useFormatter();
  const words = useDeskWords();
  const n = (value: number | null | undefined, digits = 0) =>
    value === null || value === undefined ? NOTHING : format.number(value, { maximumFractionDigits: digits });
  const bars = (rows: { label: string | null; value: number | null; share?: number | null }[]) => (
    <Bars
      words={words}
      rows={rows.map((row) => ({ ...row, share: row.share ?? null, rows: 0 }))}
    />
  );
  const figures = (items: [string, string][]) => (
    <dl className="grid grid-cols-2 gap-4">
      {items.map(([label, value]) => (
        <div key={label} className="min-w-0">
          <dt className="text-sm text-muted">{label}</dt>
          <dd className="figure text-xl font-bold tracking-tight break-words sm:text-2xl">{value}</dd>
        </div>
      ))}
    </dl>
  );

  if (view.kind === "series") {
    const points = view.points.flatMap(({ label, value }) =>
      label !== null && value !== null ? [{ label, value, rows: 0, partial: false }] : [],
    );
    const period = PERIODS.find(([shape]) => shape.test(points[0]?.label ?? ""))?.[1];
    if (period && points.length > 2) return <Line points={points} period={period} />;
    return bars(points.map((p) => ({ ...p, label: period ? words.point(p.label, period) : p.label })));
  }
  if (view.kind === "before") {
    return bars([
      { label: now ?? "", value: view.now },
      { label: before ?? words.range(view), value: view.value },
    ]);
  }
  if (view.kind === "ranking") {
    const several = view.top.length > 5;
    return (
      <div className="flex flex-col gap-5">
        {bars(view.top.slice(0, ROWS))}
        {several && view.bottom.length > 0 && (
          <div className="flex flex-col gap-2">
            <h4 className="text-sm font-semibold">{t("lowest")}</h4>
            {bars(view.bottom.slice(0, 3))}
          </div>
        )}
      </div>
    );
  }
  if (view.kind === "groups") {
    return bars(
      view.rows
        .slice(0, ROWS)
        .map((row) => ({
          label: row.key.map((part) => part ?? t("empty")).join(", "),
          value: row.values[0],
          share: row.shares?.[0],
        })),
    );
  }
  if (view.kind === "stats") {
    return (
      <div className="flex flex-col gap-5">
        {view.columns.map((c) => (
          <div key={c.name} className="flex flex-col gap-3">
            {view.columns.length > 1 && <h4 className="text-sm font-semibold">{c.name}</h4>}
            {figures([
              [t("total"), n(c.sum)],
              [t("mean"), n(c.mean, 2)],
              [t("median"), n(c.median, 2)],
              [t("count"), n(c.count)],
            ])}
          </div>
        ))}
      </div>
    );
  }
  if (view.kind === "average_day") {
    return figures([
      [t("averageDay"), n(view.average)],
      [t("daysWithSales"), n(view.days)],
    ]);
  }
  return figures([
    [t("rows"), n(view.rows)],
    [t("duplicates"), n(view.duplicate_rows)],
  ]);
}
