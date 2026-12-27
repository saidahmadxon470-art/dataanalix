import { useFormatter, useTranslations } from "next-intl";

import { NOTHING } from "@/lib/format";

type Average = {
  key?: (string | null)[];
  per: string;
  fn: string;
  column: number | null;
  periods: number;
  average: number;
};

/** More of them are read in the table of the result. */
const MOST = 10;

/**
 * What a day, a week or a month comes to on average, in our own words. The table of the result has
 * it too, under the engine's names and below every day; and the words of the model may be missing.
 */
export function AverageNotes({ data }: { data: unknown }) {
  const t = useTranslations("analyst");
  const format = useFormatter();
  const averages = (data as { averages?: Average[] } | null | undefined)?.averages ?? [];
  const meant = averages.map((item) => JSON.stringify([item.key ?? [], item.fn]));
  // The result knows its columns by number, so two sums of one day could not be told apart here.
  const clear = new Set(meant).size === averages.length;
  if (averages.length === 0 || averages.length > MOST || !clear) return null;

  const written = ({ fn, average }: Average) => {
    const value = format.number(average, { maximumFractionDigits: Math.abs(average) < 1 ? 6 : 2 });
    if (fn === "count") return t("averageRows", { value });
    return fn === "unique" ? t("averageDifferent", { value }) : value;
  };
  return (
    <ul className="flex flex-col gap-0.5 break-words">
      {averages.map((item, n) => (
        <li key={meant[n]}>
          {item.key && <strong className="font-medium">{item.key.map((k) => k ?? NOTHING).join(", ")}: </strong>}
          {t(`average_${item.per}` as "average_day", { value: written(item), count: item.periods })}
        </li>
      ))}
    </ul>
  );
}
