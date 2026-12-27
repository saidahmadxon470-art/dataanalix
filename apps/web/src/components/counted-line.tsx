import { useFormatter, useLocale, useTranslations } from "next-intl";

import type { AnalystCounted } from "@dataanalix/shared-types";

import { profitName } from "@/lib/outcome";

import { mondayOf, useDeskWords } from "./desk/words";

type Condition = AnalystCounted["conditions"][number];

const NEXT = "; ";
/** Columns that are written out; a summary may have twenty of them. */
const LISTED = 5;
const DAY = { dateStyle: "long", timeZone: "UTC" } as const;

/** A day or a moment, as the table has it: it is in no time zone, so none may move it. */
const moment = (value: string) => new Date(value.length === 10 ? value : `${value}Z`);
/** Codes are numbers too, and may be longer than a number can hold. */
const number = (value: string) => (/^-?\d+$/.test(value) ? BigInt(value) : Number(value));

/**
 * What was counted, in one line under the number: what was added up, every condition on the rows,
 * and what was taken whole. It is read from the request that the engine ran. The title and the
 * explanation are the words of a model, and may name a condition that was never set.
 */
export function CountedLine({
  counted,
  leftOut = [],
  planned = false,
}: {
  counted: AnalystCounted;
  /** Rows without a number, by column: they are in no sum, and the number cannot show it. */
  leftOut?: { column: string; count: number }[];
  planned?: boolean;
}) {
  const t = useTranslations("analyst");
  const format = useFormatter();
  const words = useDeskWords();
  const russian = useLocale() === "ru";
  const quoted = (value: string) => (russian ? `«${value}»` : `“${value}”`);
  const all = (items: string[]) => format.list(items, { type: "conjunction" });
  const any = (items: string[]) => format.list(items, { type: "disjunction" });
  const cut = (shown: string[], count: number) =>
    count > shown.length ? [...shown, t("countedMore", { count: count - shown.length })] : shown;

  /** One side of a comparison, always with its year: the other side may be of another one. */
  const side = (value: string, period: string | null | undefined) => {
    if (!period) return quoted(value);
    if (period === "day") return words.day(value, true);
    if (period !== "week") return words.point(value, period);
    return words.t("weekOf", { day: words.day(mondayOf(value), true) }).replace(/^./, (letter) => letter.toLowerCase());
  };

  const measures = counted.measures.map(({ fn, columns }) => {
    if (fn === "count" && columns.length === 0) return t("counted_rows");
    if (fn === "per") return t("counted_per", { column: columns[0], per: columns[1] });
    return t(`counted_${fn}`, { names: all(cut(columns.slice(0, LISTED), columns.length)) });
  });
  const [first, second] = counted.compared;
  const groups = counted.groups.map(({ column, period }) =>
    second !== undefined
      ? t("countedSides", {
          column,
          from: side(first, period),
          to: side(second, period),
        })
      : period
        ? t(`countedBy_${period}`, { column })
        : t("countedEach", { column }),
  );

  const condition = ({ column, kind, op, values, count }: Condition) => {
    const exact = op === "in" || op === "ne";
    const written = (value: string) => {
      if (kind === "text") return quoted(value);
      if (kind === "number") {
        return format.number(number(value), {
          maximumFractionDigits: 6,
          useGrouping: exact ? false : "min2", // a year is "2026", an amount "100 000"
        });
      }
      const time = value.length === 10 ? {} : ({ timeStyle: "short" } as const);
      return format.dateTime(moment(value), { ...DAY, ...time });
    };
    const names = cut(values.map(written), count);
    switch (op) {
      case "is_missing":
        return t("countedEmpty", { column });
      case "not_missing":
        return t("countedFilled", { column });
      case "in":
        return t("countedOnly", { column, names: all(names) });
      case "ne":
        return t("countedNot", { column, names: all(names) });
      case "contains":
        return t("countedHas", { column, names: any(names) });
      case "between":
        return kind === "date"
          ? t("countedDays", {
              column,
              value: format.dateTimeRange(moment(values[0]), moment(values[1]), DAY),
            })
          : t("countedBetween", { column, from: names[0], to: names[1] });
      default:
        return t(`${kind === "date" ? "countedDay" : "counted"}_${op}`, { column, value: names[0] });
    }
  };

  const parts = [[all(measures), ...groups].join(", "), ...counted.conditions.map(condition)];
  // A comparison takes the rows of its two sides, which are named already.
  if (counted.conditions.length === 0 && second === undefined) parts.push(t("countedEveryRow"));
  if (counted.whole.length > 0) parts.push(t("countedWhole", { names: all(counted.whole) }));
  for (const { column, count } of leftOut) {
    parts.push(
      profitName(column) ? t("countedNoProfit", { count }) : t("countedLeftOut", { column, count }),
    );
  }
  return (
    <p className="text-sm break-words text-muted">
      <span className="font-semibold text-ink">{t(planned ? "countedPlanned" : "countedDone")}:</span>{" "}
      {parts.join(NEXT)}
    </p>
  );
}
