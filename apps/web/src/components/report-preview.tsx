import { useFormatter, useTranslations } from "next-intl";

/** The part of a stored report this screen draws (see services/api/app/reports/view.py). */
type Item = { label: string | null; value: number | null; share?: number | null };
type View =
  | { kind: "series"; points: { label: string | null; value: number | null }[]; total_points: number }
  | { kind: "ranking"; top: Item[]; bottom: Item[] }
  | { kind: "groups"; rows: { key: (string | null)[]; values: (number | null)[] }[]; group_count: number }
  | { kind: "stats"; columns: { name: string; count?: number; sum?: number; mean?: number; median?: number }[] }
  | { kind: "average_day"; average: number; days: number }
  | { kind: "quality"; rows: number; duplicate_rows: number; duplicate_percent: number };

export type PreviewSection = { id: string; title: string; state: string; view?: View };

const BARS = 24;
const ROWS = 10;
const th = "px-3 py-2 text-left text-xs font-semibold text-muted";
const td = "px-3 py-2 tabular-nums";

function Table({ head, rows }: { head: string[]; rows: (string | number)[][] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-line">
      <table className="w-full text-sm">
        <thead className="bg-canvas">
          <tr>
            {head.map((h, i) => (
              <th key={h} scope="col" className={`${th} ${i > 0 ? "text-right" : ""}`}>
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {rows.map((row, r) => (
            <tr key={r}>
              {row.map((cell, i) => (
                <td key={i} className={`${td} ${i > 0 ? "text-right" : "break-words"}`}>
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** A compact look at one section's numbers. The files hold the full tables. */
export function ReportPreview({ view }: { view: View }) {
  const t = useTranslations("reports.preview");
  const format = useFormatter();
  const n = (value: number | null | undefined, digits = 2) =>
    value === null || value === undefined ? "–" : format.number(value, { maximumFractionDigits: digits });
  const name = (label: string | null) => label ?? t("empty");

  if (view.kind === "series") {
    const points = view.points.slice(-BARS);
    const top = Math.max(0, ...points.map((p) => p.value ?? 0));
    return (
      <div className="flex flex-col gap-2">
        <div
          role="img"
          aria-label={t("seriesLabel", { count: points.length })}
          className="flex h-40 items-end gap-1 border-b border-line"
        >
          {points.map((p, i) => (
            <div
              key={i}
              title={`${name(p.label)}: ${n(p.value, 0)}`}
              className="min-h-px flex-1 rounded-t bg-brand-600"
              style={{ height: `${top > 0 ? Math.max(0, ((p.value ?? 0) / top) * 100) : 0}%` }}
            />
          ))}
        </div>
        <p className="flex justify-between text-xs text-muted">
          <span>{name(points[0]?.label ?? null)}</span>
          <span>{t("peak", { value: n(top, 0) })}</span>
          <span>{name(points.at(-1)?.label ?? null)}</span>
        </p>
      </div>
    );
  }
  if (view.kind === "ranking") {
    const rows = (items: Item[]) => items.slice(0, 5).map((i) => [name(i.label), n(i.value, 0), n(i.share, 1)]);
    return (
      <div className="grid gap-3 lg:grid-cols-2">
        <Table head={[t("highest"), t("value"), t("share")]} rows={rows(view.top)} />
        <Table head={[t("lowest"), t("value"), t("share")]} rows={rows(view.bottom)} />
      </div>
    );
  }
  if (view.kind === "groups") {
    return (
      <Table
        head={[t("group"), t("value")]}
        rows={view.rows.slice(0, ROWS).map((r) => [r.key.map(name).join(" · "), n(r.values[0], 0)])}
      />
    );
  }
  if (view.kind === "stats") {
    return (
      <Table
        head={[t("column"), t("count"), t("total"), t("mean"), t("median")]}
        rows={view.columns.map((c) => [c.name, n(c.count, 0), n(c.sum, 0), n(c.mean), n(c.median)])}
      />
    );
  }
  if (view.kind === "average_day") {
    return (
      <Table
        head={[t("averageDay"), t("daysWithSales")]}
        rows={[[n(view.average), n(view.days, 0)]]}
      />
    );
  }
  return (
    <Table
      head={[t("rows"), t("duplicates"), t("duplicatePercent")]}
      rows={[[n(view.rows, 0), n(view.duplicate_rows, 0), n(view.duplicate_percent)]]}
    />
  );
}
