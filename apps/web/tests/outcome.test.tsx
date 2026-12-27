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
      ["Karta", 270000, 9, 30000],
      ["Naqd", 1383500, 18, 76861.1111111],
    ]);
    expect(of("repeated").figures[0]).toEqual({ label: "repeated", value: 3, note: "ofAll", part: 27 });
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
