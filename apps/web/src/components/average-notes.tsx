import { useFormatter, useTranslations } from "next-intl";

import { NOTHING } from "@/lib/format";
import { profitName, type Average, type Column, type Measure } from "@/lib/outcome";

/** More of them are read in the table of the result. */
const MOST = 10;

/**
 * What a day, a week or a month comes to on average, in our own words. The table of the result has
 * it too, under the engine's names and below every day; and the words of the model may be missing.
 */
export function AverageNotes({
  data,
  columns = [],
  asked,
}: {
  data: unknown;
  columns?: Column[];
  /** The period whose average was asked for: that of each name is told above already. */
  asked?: string | null;
}) {
  const t = useTranslations("analyst");
  const format = useFormatter();
  const result = (data ?? {}) as { averages?: Average[]; measures?: Measure[]; measure?: Measure };
  const has = (fn: string, column: number | null) =>
    (result.measures ?? [result.measure]).some((one) => one?.fn === fn && one.column === column);
  // Beside a mean the engine tells what a day adds up to. For prices that is nonsense, so it is
  // told only when somebody asked for an average day.
  const averages = (result.averages ?? []).filter(
    ({ fn, column }) => asked || fn !== "sum" || has("sum", column) || !has("mean", column),
  );
  const meant = averages.map((item) => JSON.stringify([item.key ?? [], item.fn]));
  // Two sums of one day, pieces and money, are told apart by the names of their columns.
  const clear = new Set(meant).size === averages.length;
  const nameOf = ({ column }: Average) => columns.find((one) => one.index === column)?.name;
  if (averages.length === 0 || averages.length > MOST) return null;
  if (!clear && averages.some((item) => item.column !== null && !nameOf(item))) return null;
  if (asked && averages.some((item) => item.key)) return null;

  const written = ({ fn, average }: Average) => {
    const value = format.number(average, { maximumFractionDigits: Math.abs(average) < 1 ? 6 : 2 });
    if (fn === "count") return t("averageRows", { value });
    return fn === "unique" ? t("averageDifferent", { value }) : value;
  };
  const about = (item: Average) => {
    const name = clear || item.column === null ? undefined : nameOf(item);
    const names = [...(item.key ?? []).map((key) => key ?? NOTHING), ...(name ? [profitName(name) ?? name] : [])];
    return names.join(", ");
  };
  return (
    <ul className="flex flex-col gap-0.5 break-words">
      {averages.map((item, n) => (
        <li key={n}>
          {about(item) && <strong className="font-medium">{about(item)}: </strong>}
          {t(`average_${item.per}` as "average_day", { value: written(item), count: item.periods })}
        </li>
      ))}
    </ul>
  );
}
