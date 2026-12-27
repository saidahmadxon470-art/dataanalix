import { cleanup, render } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Outcome } from "@/components/outcome";
import { outcomeOf, periodOf, profitName, type Naming } from "@/lib/outcome";

import en from "../messages/en.json";
import ru from "../messages/ru.json";
import uz from "../messages/uz.json";
// Made by the engine itself: services/api/scripts/export_results.py.
import results from "./results.json";

afterEach(cleanup);
vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });

const MESSAGES = { en, uz, ru };
const NAMES = ["Sana", "Mahsulot", "Soni", "Summa", "To'lov"];
const say: Naming = {
  measure: ({ fn, column }) => (column === null ? fn : `${fn} ${NAMES[column]}`),
  column: (index) => NAMES[index],
  group: (key, period) => (key === null ? "(empty)" : period ? `${period} ${key}` : key),
  range: (from, to) => `${from}..${to}`,
  word: (key) => key,
  average: ({ fn, column }, period) => `${fn} ${column === null ? "rows" : NAMES[column]} per ${period}`,
  over: (name, count, period) => `${name} (${count} ${period})`,
};
const of = (name: string) => {
  const one = results.find((result) => result.name === name)!;
  return outcomeOf(one.operation, one.data, say)!;
};

describe("a result of the engine", () => {
  it.each(results.map((one) => [one.name, one] as const))("is read whole: %s", (_, one) => {
    const outcome = outcomeOf(one.operation, one.data, say)!;
    const { figures, line, lists, table } = outcome;
    expect(figures.length + lists.length + (line ? 1 : 0) + (table ? 1 : 0)).toBeGreaterThan(0);
    for (const row of table?.rows ?? []) expect(row).toHaveLength(table!.head.length);
    const values = [
      ...figures.flatMap((figure) => [figure.label, figure.value]),
      ...(line?.points ?? []).flatMap((point) => [point.label, point.value]),
      ...lists.flatMap((list) => list.bars.flatMap((bar) => [bar.label, bar.value])),
      ...(table ? [...table.head, ...table.kinds, ...table.rows.flat()] : []),
    ];
    for (const value of values) {
      expect(value).not.toBeUndefined();
      expect(value).not.toBeNaN();
      expect(String(value)).not.toMatch(/undefined|NaN|\[object/);
    }
  });

  describe("for a question about an average day or month", () => {
    const average = (key: (string | null)[] | null, value: number, more: object = {}) => ({
      ...(key && { key }), per: "day", fn: "sum", column: 3, periods: 169, average: value, ...more,
    });
    const days = {
      group_by: [{ column: 1, period: null }, { column: 0, period: "day" }],
      measures: [{ fn: "sum", column: 3 }],
      totals: [900], group_count: 2,
      groups: [
        { key: ["Choy", "2026-10-01"], values: [500], shares: [55.6] },
        { key: ["Non", "2026-10-01"], values: [400], shares: [44.4] },
      ],
    };

    it("begins with that number, and keeps what it was made of", () => {
      const month = results.find((one) => one.name === "by month")!;
      const plain = outcomeOf(month.operation, month.data, say)!;
      const asked = outcomeOf(month.operation, month.data, say, "month")!;
      const [own] = (month.data as unknown as { averages: { average: number }[] }).averages;
      expect(asked.figures[0]).toEqual({ label: "sum Summa per month", value: Math.round(own.average) });
      expect(asked.figures.slice(1)).toEqual(plain.figures);
      expect([asked.line, asked.table]).toEqual([plain.line, plain.table]);
    });

    it("compares the branches by it, and does not list their days", () => {
      const averages = [average(["Choy"], 1540130.18), average([null], 12.345, { periods: 3 })];
      expect(outcomeOf("aggregate", { ...days, averages }, say, "day")).toEqual({
        figures: [],
        lists: [{
          title: "sum Summa per day",
          bars: [{ label: "Choy (169 day)", value: 1540130 }, { label: "(empty) (3 day)", value: 12.345 }],
        }],
        table: {
          head: ["Mahsulot", "sum Summa per day"], kinds: ["text", "number"],
          rows: [["Choy (169 day)", 1540130.18], ["(empty) (3 day)", 12.345]], left: 0,
        },
      });
      const many = outcomeOf("aggregate", { ...days, averages, averages_count: 240 }, say, "day");
      expect(many!.table!.left).toBe(238);
    });

    it("tells pieces and money apart", () => {
      const pieces = { column: 2, average: 7 };
      const averages = [average(["Choy"], 100), average(["Choy"], 0, pieces), average(["Non"], 90)];
      const { lists, table } = outcomeOf("aggregate", { ...days, averages }, say, "day")!;
      expect(lists.map((list) => [list.title, list.bars.length])).toEqual([
        ["sum Summa per day", 2], ["sum Soni per day", 1],
      ]);
      expect(table!.rows).toEqual([["Choy (169 day)", 100, 7], ["Non (169 day)", 90, null]]);
    });

    it("stays as it is when the result has no such average", () => {
      const plain = outcomeOf("aggregate", days, say);
      expect(outcomeOf("aggregate", days, say, "day")).toEqual(plain);
      expect(outcomeOf("aggregate", { ...days, averages: [average(["Choy"], 1)] }, say, "month")).toEqual(plain);
    });
  });

  it("calls the worked-out profit by one word", () => {
    expect(profitName("Foyda (Summa − Tannarxi × Soni)")).toBe("Foyda");
    expect(profitName("Прибыль (Сумма (сум) − Себестоимость)")).toBe("Прибыль");
    for (const own of ["Foyda", "Summa (so'm)", "Foyda (so'm)", "Farq (1-2)"]) expect(profitName(own)).toBeNull();
    const total = results.find((result) => result.name === "total")!;
    const columns = NAMES.map((name, index) => ({ index, name: index === 3 ? "Foyda (Summa − Tannarxi)" : name }));
    const { container } = render(
      <NextIntlClientProvider locale="uz" messages={uz} timeZone="Asia/Tashkent">
        <Outcome operation={total.operation} data={total.data} columns={columns} />
      </NextIntlClientProvider>,
    );
    expect(container.textContent).toContain("Foyda, jami");
    expect(container.textContent).not.toContain("Tannarxi");
  });

  it("keeps every number as it was calculated", () => {
    expect(of("total").figures).toEqual([
      { label: "sum Summa", value: 1653500 },
      { label: "count", value: 27 },
    ]);
    expect(of("two months")).toMatchObject({
      figures: [
        { label: "difference", value: 111500 },
        { label: "change", value: 79.9283, kind: "change" },
      ],
      lists: [{ bars: [{ label: "month 2026-01", value: 139500 }, { label: "month 2026-02", value: 251000 }] }],
    });
    expect(of("ratio by name").table!.rows).toEqual([
      ["Karta", 30000, 270000, 9],
      ["Naqd", 76861.1111111, 1383500, 18],
    ]);
    expect(of("repeated").figures[0]).toEqual({ label: "repeated", value: 3, note: "ofAll", part: 27 });
  });

  it("tells the average receipt first, and draws it over time or by branch", () => {
    const receipt = (name: string) => {
      const one = results.find((result) => result.name === name)!;
      return outcomeOf(one.operation, one.data, say, "receipt")!;
    };
    const names = ["sum Summa per receipt", "sum Summa", "receipts"];
    const whole = receipt("a receipt");
    // A sum of thousands is told without its hundredths; the parts are as they were counted.
    expect(whole.figures).toEqual(
      [236214, 1653500, 7].map((value, n) => ({ label: names[n], value })),
    );
    expect(whole.table).toBeUndefined();
    const months = receipt("a receipt by month");
    expect(months.figures).toEqual(whole.figures);
    expect(months.line!.points).toHaveLength(3);
    expect(months.table!.head).toEqual(["Sana", ...names]);
    const branches = receipt("a receipt by name");
    expect(branches.lists[0].bars.map((bar) => bar.label)).toEqual(["Naqd", "Karta"]);
    expect(branches.lists[0].bars[0].value).toBe(branches.table!.rows[0][1]);
    expect(receipt("a receipt by two")).toMatchObject({ lists: [], table: { left: 0 } });
    // The same calculation asked for by a program says what it is: one number by another.
    expect(of("a receipt").figures[0].label).toBe("ratio");
  });

  it("draws a line over time, but not through the best days alone", () => {
    expect(of("by month").line?.points.map((point) => point.value)).toEqual([139500, 251000, 1263000]);
    // The file begins on January 3 and ends on March 23: both ends are unfinished months.
    expect(of("over time").line?.points.map((point) => point.partial)).toEqual([true, false, true]);
    const best = of("best days");
    expect(best.line).toBeUndefined();
    expect(best.lists[0]).toMatchObject({ left: 12, bars: [{ label: "day 2026-03-03", value: 949500 }, {}, {}] });
  });

  it("shows the two ends of a long list, and a short one once", () => {
    expect(of("many in order").lists.map((list) => list.title)).toEqual(["highest", "lowest"]);
    expect(of("few in order").lists).toHaveLength(1);
  });

  it("tells no parts of a whole where one of them is a loss", () => {
    const shares = (operation: string, data: object) =>
      outcomeOf(operation, data, say)!.lists.flatMap((list) => list.bars.map((bar) => bar.share));
    const row = (value: string, result: number, share: number) => ({ value, result, share });
    const ranked = (last: number) => ({
      measure: { fn: "sum", column: 3 }, categories: 9, total: 90,
      top: [row("Non", 60, 66.7)], bottom: [row("Choy", last, last / 0.9)],
    });
    expect(shares("ranking", ranked(9))).toEqual([66.7, 10]);
    expect(shares("ranking", ranked(-9))).toEqual([null, null]);
    const grouped = (last: number) => ({
      measures: [{ fn: "sum", column: 3 }], group_by: [{ column: 1, period: null }], totals: [90], group_count: 2,
      groups: [{ key: ["Non"], values: [60], shares: [66.7] }, { key: ["Choy"], values: [last], shares: [1] }],
    });
    expect(shares("aggregate", grouped(30))).toEqual([66.7, 1]);
    expect(shares("aggregate", grouped(-30))).toEqual([null, null]);
    expect(outcomeOf("aggregate", grouped(-30), say)!.table!.head).toEqual(["Mahsulot", "sum Summa"]);
  });

  it("tells dates as days", () => {
    const [, , dates] = of("columns").table!.rows;
    expect(dates).toContain("day 2026-01-03");
    expect(dates).toContain("day 2026-03-23");
  });

  it("says nothing about an operation it does not know", () => {
    expect(outcomeOf("clean", {}, say)).toBeNull();
    expect(outcomeOf("aggregate", null, say)).toBeNull();
  });
});

it("writes periods as the engine does", () => {
  expect(periodOf("2026-01-01", "week")).toBe("2026-W01");
  expect(periodOf("2027-01-01", "week")).toBe("2026-W53");
  expect(periodOf("2024-12-30", "week")).toBe("2025-W01");
  expect(periodOf("2026-08-05", "quarter")).toBe("2026-Q3");
  expect(periodOf("2026-08-05", "month")).toBe("2026-08");
  expect(periodOf("2026-08-05", "year")).toBe("2026");
  expect(periodOf("2026-08-05", "day")).toBe("2026-08-05");
});

describe.each(["en", "uz", "ru"] as const)("a result on the page, in %s", (locale) => {
  const show = (operation: string, data: unknown, columns: { index: number; name: string }[] = []) =>
    render(
      <NextIntlClientProvider locale={locale} messages={MESSAGES[locale]} timeZone="Asia/Tashkent">
        <Outcome operation={operation} data={data} columns={columns} />
      </NextIntlClientProvider>,
    ).container.textContent!;

  it.each(results.map((one) => [one.name, one] as const))("has words for %s", (_, one) => {
    const text = show(one.operation, one.data, one.columns);
    expect(text.length).toBeGreaterThan(3);
    expect(text).not.toMatch(/undefined|NaN|null|\{|\}|\[object|T00:00|outcome\./);
  });

  it("says that a result of an older form cannot be shown", () => {
    expect(show("aggregate", { city: "Samarqand" })).toBe(MESSAGES[locale].outcome.unreadable);
    expect(show("aggregate", null)).toBe("");
  });
});
