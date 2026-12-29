import { useFormatter, useTranslations } from "next-intl";

import type { DashboardInsight } from "@dataanalix/shared-types";

/** The Monday of a week written "2026-W52". The week with 4 January is the first one. */
export function mondayOf(week: string): string {
  const [year, number] = week.split("-W").map(Number);
  const fourth = new Date(Date.UTC(year, 0, 4));
  const monday = 4 - ((fourth.getUTCDay() + 6) % 7) + (number - 1) * 7;
  return new Date(Date.UTC(year, 0, monday)).toISOString().slice(0, 10);
}

/**
 * Numbers and days as the desk writes them. Days are put together from our own names of months:
 * a browser may know no Uzbek ones, and what it wrote would differ from what the server sent.
 */
export function useDeskWords() {
  const t = useTranslations("desk");
  const format = useFormatter();

  const plain = (value: number, digits: number) =>
    format.number(value, { maximumFractionDigits: digits, useGrouping: "always" });

  /** For places without room: "12.4 mln". */
  const short = (value: number) => {
    const size = Math.abs(value);
    const [unit, by] =
      size >= 1e9
        ? (["billion", 1e9] as const)
        : size >= 1e6
          ? (["million", 1e6] as const)
          : size >= 1e4
            ? (["thousand", 1e3] as const)
            : [null, 1];
    if (!unit) return plain(value, size >= 100 || Number.isInteger(value) ? 0 : 1);
    const scaled = value / by;
    return t("shortNumber", { value: plain(scaled, size / by >= 100 ? 0 : 1), unit: t(unit) });
  };

  /** Whole amounts are read digit by digit, so they are written in full while they fit. */
  const number = (value: number) =>
    Math.abs(value) >= 1e10 ? short(value) : plain(value, Math.abs(value) >= 100 ? 0 : 2);

  const percent = (value: number) => {
    const size = Math.abs(value);
    return format.number(size / 100, {
      style: "percent",
      maximumFractionDigits: size >= 10 || Number.isInteger(size) ? 0 : 1,
    });
  };

  const month = (key: string) => key as "m1";
  const day = (iso: string, withYear = false) => {
    const [year, m, d] = iso.split("-");
    const named = { day: String(Number(d)), month: t(`months.${month(`m${Number(m)}`)}`) };
    return withYear ? t("dayYear", { ...named, year }) : t("dayOf", named);
  };

  const monthName = (iso: string) => t(`monthNames.${month(`m${Number(iso.split("-")[1])}`)}`);

  /** A point of the line: a day, a week or a month. */
  const point = (label: string, period: string) => {
    if (period === "day") return day(label);
    if (period === "week") return t("weekOf", { day: day(mondayOf(label)) });
    if (period === "year") return label;
    const [year, m] = label.split("-");
    if (period === "quarter") return t("quarterOf", { quarter: m.slice(1), year });
    return t("monthOf", { month: monthName(label), year });
  };

  /**
   * Two days as one stretch of time; the years only where they are needed to tell them apart. Of a
   * file that knows no days, `inMonths`, only the months are named.
   */
  const range = ({ first, last }: { first: string; last: string }, inMonths = false) => {
    const years = first.slice(0, 4) !== last.slice(0, 4);
    if (inMonths) {
      if (first.slice(0, 7) === last.slice(0, 7)) return point(first, "month");
      const named = years ? (iso: string) => point(iso, "month") : monthName;
      return t("range", { first: named(first), last: named(last) });
    }
    if (first === last) return day(first);
    if (first.slice(0, 7) === last.slice(0, 7)) {
      const [from, to] = [first, last].map((iso) => String(Number(iso.slice(8, 10))));
      const month = t(`months.${`m${Number(first.slice(5, 7))}` as "m1"}`);
      return t("daysOf", { month, first: from, last: to });
    }
    return t("range", { first: day(first, years), last: day(last, years) });
  };

  /** A mark under the line; `years` where it runs over more than one, to tell them apart. */
  const tick = (label: string, period: string, years = false) =>
    period === "month"
      ? years
        ? point(label, period)
        : monthName(label)
      : period === "day" || period === "week"
        ? day(period === "week" ? mondayOf(label) : label, years)
        : point(label, period);

  const weekday = (number: number) => t(`weekdays.${`d${number}` as "d1"}`);
  const weekdayShort = (number: number) => t(`weekdaysShort.${`d${number}` as "d1"}`);
  const name = (label: string | null | undefined) => label ?? t("empty");

  /** What stands out, as a sentence and what to do about it. */
  const told = ({ code, facts }: DashboardInsight): { text: string; advice: string | null } => {
    const is = (key: string) => Number(facts[key] ?? 0);
    const label = String(facts.label ?? "");
    switch (code) {
      case "up":
      case "down":
      case "same": {
        const key = `told.${code}_${facts.period}` as "told.up_week";
        return {
          text: t(key, { periods: is("periods"), percent: percent(is("percent")) }),
          advice: code === "same" ? null : t(`advice.${code}`),
        };
      }
      case "margin":
        return is("value") > 0
          ? { text: t("told.margin", { percent: plain(is("percent"), 0) }), advice: null }
          : {
              text: t("told.marginLoss", { value: number(Math.abs(is("value"))) }),
              advice: t("advice.marginLoss"),
            };
      case "loss": {
        const value = number(Math.abs(is("value")));
        const text =
          is("count") > 1
            ? t("told.lossMany", { count: is("count"), label, value })
            : t("told.loss", { label, value });
        return { text, advice: t("advice.loss") };
      }
      case "best":
      case "best_pieces":
        return {
          text: t(`told.${code}`, { label, percent: percent(is("percent")) }),
          advice: t("advice.best"),
        };
      case "pareto":
        return {
          text: t("told.pareto", { count: is("count"), goods: is("goods") }),
          advice: t("advice.pareto"),
        };
      case "asleep": {
        const labels = (facts.labels as string[] | undefined) ?? [];
        const names = labels.join(", ");
        const text =
          is("count") > labels.length
            ? t("told.asleepMany", { count: is("count"), names })
            : t("told.asleep", { names });
        return { text, advice: t("advice.asleep") };
      }
      case "mover_up":
      case "mover_down":
        return {
          text: t(`told.${code}`, { label, percent: percent(is("percent")) }),
          advice: t(`advice.${code}`),
        };
      case "weekday":
        return {
          text: t("told.weekday", { strong: weekday(is("strong")), weak: weekday(is("weak")) }),
          advice: t("advice.weekday"),
        };
      case "unusual_high":
      case "unusual_low":
        return {
          text: t(`told.${code}`, {
            day: day(String(facts.day)),
            value: number(is("value")),
            usual: number(is("usual")),
          }),
          advice: t(`advice.${code}`),
        };
      case "forecast":
      case "forecast_pieces":
        return {
          text: t(`told.${code}`, {
            value: short(is("value")),
            low: short(is("low")),
            high: short(is("high")),
          }),
          advice: t("advice.forecast", { error: percent(is("error")) }),
        };
      default:
        return { text: "", advice: null };
    }
  };

  return { t, number, short, percent, day, range, point, tick, weekday, weekdayShort, name, told };
}

export type DeskWords = ReturnType<typeof useDeskWords>;
