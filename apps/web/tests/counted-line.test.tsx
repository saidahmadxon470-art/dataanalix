import { cleanup, render } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { AnalystCounted, AnalystMessage } from "@dataanalix/shared-types";

import { AnswerView } from "@/components/answer-view";
import { CountedLine } from "@/components/counted-line";

import en from "../messages/en.json";
import ru from "../messages/ru.json";
import uz from "../messages/uz.json";

vi.mock("@/actions/analyst", () => ({ confirmPlan: vi.fn() }));

afterEach(cleanup);

const MESSAGES = { en, uz, ru };
type Locale = keyof typeof MESSAGES;
type Condition = AnalystCounted["conditions"][number];
type Measure = AnalystCounted["measures"][number];
type Group = AnalystCounted["groups"][number];

/** As it is read: the spaces inside numbers and dates are of several kinds. */
const plain = (text: string | null) => (text ?? "").replace(/[\u00a0\u2009\u202f]/g, " ");

const page = (node: React.ReactNode, locale: Locale, timeZone = "Asia/Tashkent") => {
  const { container } = render(
    <NextIntlClientProvider locale={locale} messages={MESSAGES[locale]} timeZone={timeZone}>
      {node}
    </NextIntlClientProvider>,
  );
  return container;
};

const SUM: Measure = { fn: "sum", columns: ["Сумма"] };
const NOTHING = { measures: [SUM], groups: [], compared: [], conditions: [], whole: [] };

const line = (over: Partial<AnalystCounted>, locale: Locale = "en", planned = false) => {
  const counted = { ...NOTHING, ...over };
  const text = plain(page(<CountedLine counted={counted} planned={planned} />, locale).textContent);
  cleanup();
  return text;
};

const condition = (
  column: string, kind: Condition["kind"], op: Condition["op"], ...values: string[]
): Condition => ({ column, kind, op, values, count: values.length });

/** One part of the line in both languages: what was measured, by what groups, or the conditions. */
const inBoth = (over: Partial<AnalystCounted>, part: (text: string) => string) =>
  (["en", "uz"] as const).map((locale) => part(line(over, locale)));
const beginning = (text: string) => text.slice(text.indexOf(": ") + 2).split("; ")[0];
const measured = (...measures: Measure[]) => inBoth({ measures }, beginning);
const grouped = (group: Group, ...compared: string[]) =>
  inBoth({ groups: [group], compared }, (text) => beginning(text).replace(/^.*?, /, ""));
const narrowed = (...conditions: Condition[]) =>
  inBoth({ conditions }, (text) => text.slice(text.indexOf("; ") + 2));

describe("the line that says what was counted", () => {
  it("says that a sum was divided by the receipts", () => {
    const measures: Measure[] = [{ fn: "per", columns: ["Summa", "Chek"] }];
    const told = (["en", "uz", "ru"] as const).map((locale) => beginning(line({ measures }, locale)));
    expect(told).toEqual([
      "sum of Summa divided by the number of different Chek",
      "Summa yig'indisi turli Chek soniga bo'lingan",
      "сумма «Summa», делённая на количество разных «Chek»",
    ]);
  });

  it("ends with the rows that have no number", () => {
    const told = (locale: Locale, count: number, column = "Foyda") => {
      const text = plain(
        page(<CountedLine counted={NOTHING} leftOut={[{ column, count }]} />, locale).textContent,
      );
      cleanup();
      return text.split("; ").at(-1);
    };
    expect(told("uz", 1200)).toBe("Foyda: 1 200 ta qatorda son yo'q, ular kirmadi");
    expect(told("ru", 1)).toBe("Foyda: в 1 строке нет числа, она не вошла");
    expect(told("ru", 23)).toBe("Foyda: в 23 строках нет числа, они не вошли");
    expect(told("en", 1)).toBe("Foyda: 1 row has no number and is not in it");
    expect(told("en", 21)).toBe("Foyda: 21 rows have no number and are not in it");
    expect(line({})).not.toContain("no number");
    // The profit that the server works out from the costs is no column of the file.
    expect(told("uz", 38, "Foyda (Summa − Tannarxi × Soni)")).toBe(
      "38 ta savdoning foydasi noma'lum (masalan, tannarxi yozilmagan), ular kirmadi",
    );
    expect(told("ru", 2, "Прибыль (Сумма − Себестоимость)")).toBe(
      "у 2 продаж прибыль неизвестна (например, не указана себестоимость), они не вошли",
    );
    expect(told("en", 1, "Profit (Amount − Unit cost × Quantity)")).toBe(
      "the profit of 1 sale is not known (no cost is written, for example), and it is not in it",
    );
  });

  // Two real models counted all the goods sold on credit, and called them telephones.
  it("names each condition, and what has none", () => {
    const counted: Partial<AnalystCounted> = {
      measures: [{ fn: "sum", columns: ["Дона"] }],
      conditions: [condition("Тўлов", "text", "in", "Бўлиб тўлаш")],
      whole: ["Товар", "Сана"],
    };
    expect(line(counted)).toBe(
      "Calculated: sum of Дона; Тўлов: only “Бўлиб тўлаш”; Товар and Сана: all",
    );
    expect(line(counted, "uz")).toBe(
      "Hisoblandi: Дона yig'indisi; Тўлов: faqat “Бўлиб тўлаш”; Товар va Сана: hammasi",
    );
    expect(line(counted, "en", true)).toMatch(/^Will be calculated: sum of Дона/);
    expect(line(counted, "uz", true)).toMatch(/^Hisoblanadi: Дона yig'indisi/);
  });

  it("speaks Russian too", () => {
    const counted: Partial<AnalystCounted> = {
      groups: [{ column: "Филиал", period: null }],
      conditions: [
        condition("Товар", "text", "in", "Телефон", "Планшет"),
        condition("Сумма", "number", "gte", "100000.5"),
        condition("Дата", "date", "between", "2026-12-01", "2026-12-31"),
      ],
      whole: ["Оплата"],
    };
    expect(line(counted, "ru")).toBe(
      "Посчитано: сумма «Сумма», по каждому «Филиал»; Товар: только «Телефон» и «Планшет»; " +
        "Сумма: не меньше 100 000,5; Дата: 1–31 декабря 2026 г.; Оплата: все",
    );
  });

  it("says so when no row was left out", () => {
    const counted = { whole: ["Номенклатура", "Дата", "Вид оплаты"] };
    expect(line(counted)).toBe(
      "Calculated: sum of Сумма; all rows; Номенклатура, Дата, and Вид оплаты: all",
    );
    expect(line(counted, "uz")).toBe(
      "Hisoblandi: Сумма yig'indisi; hamma qatorlar; Номенклатура, Дата va Вид оплаты: hammasi",
    );
    expect(line({})).toBe("Calculated: sum of Сумма; all rows"); // a table with other names
  });

  it("tells every measure in words", () => {
    const of = (fn: Measure["fn"], ...columns: string[]) => measured({ fn, columns });
    expect(of("count")).toEqual(["number of rows", "qatorlar soni"]);
    expect(of("count", "Чек")).toEqual([
      "number of rows with Чек filled in", "Чек to'ldirilgan qatorlar soni",
    ]);
    expect(of("unique", "Мижоз")).toEqual(["number of different Мижоз", "turli Мижоз soni"]);
    // Models took it for the average of a day.
    expect(of("mean", "summa")).toEqual(["average summa per row", "bitta qatorga o'rtacha summa"]);
    expect(of("median", "summa")).toEqual(["median of summa", "summa medianasi"]);
    expect(of("min", "narxi")).toEqual(["smallest narxi", "eng kichik narxi"]);
    expect(of("max", "narxi")).toEqual(["largest narxi", "eng katta narxi"]);
    expect(of("variance", "summa")).toEqual(["variance of summa", "summa dispersiyasi"]);
    expect(of("std_dev", "summa")).toEqual([
      "standard deviation of summa", "summa standart og'ishi",
    ]);
    expect(of("summary", "narxi", "soni")).toEqual([
      "main figures of narxi and soni", "narxi va soni ko'rsatkichlari",
    ]);
    expect(of("distribution", "narxi")).toEqual(["spread of narxi", "narxi taqsimoti"]);
    expect(of("correlation", "narxi", "soni")).toEqual([
      "relation between narxi and soni", "narxi va soni bog'liqligi",
    ]);
    expect(of("duplicates")).toEqual(["repeated rows", "takroriy qatorlar"]);
    expect(measured(SUM, { fn: "count", columns: [] })).toEqual([
      "sum of Сумма and number of rows", "Сумма yig'indisi va qatorlar soni",
    ]);
    expect(of("summary", "a", "b", "c", "d", "e", "f", "g")).toEqual([
      "main figures of a, b, c, d, e, and 2 more",
      "a, b, c, d, e va yana 2 ta ko'rsatkichlari",
    ]);
  });

  it("tells the groups, the periods, and the two sides of a comparison", () => {
    expect(grouped({ column: "Филиал", period: null })).toEqual([
      "for each Филиал", "har bir Филиал bo'yicha",
    ]);
    const words = {
      day: ["day by day (sana)", "kunma-kun (sana)"],
      week: ["week by week (sana)", "haftama-hafta (sana)"],
      month: ["month by month (sana)", "oyma-oy (sana)"],
      quarter: ["quarter by quarter (sana)", "chorakma-chorak (sana)"],
      year: ["year by year (sana)", "yilma-yil (sana)"],
    } as const;
    for (const period of ["day", "week", "month", "quarter", "year"] as const) {
      expect(grouped({ column: "sana", period })).toEqual(words[period]);
    }
    expect(grouped({ column: "tolov", period: null }, "naqd", "karta")).toEqual([
      "“naqd” against “karta” (tolov)", "“naqd” va “karta” solishtiruvi (tolov)",
    ]);
    // Months, weeks and days by name, each with its year: the two may be of different ones.
    const sides = {
      month: ["2025-12", "2026-12"], week: ["2026-W01", "2026-W48"], day: ["2025-12-31", "2026-12-24"],
      quarter: ["2026-Q3", "2026-Q4"], year: ["2025", "2026"],
    } as const;
    const told = Object.entries(sides).map(([period, two]) =>
      line({ groups: [{ column: "sana", period: period as "month" }], compared: [...two] }, "ru"),
    );
    expect(told.map((text) => text.split("сравнение: ")[1].split(" (sana)")[0])).toEqual([
      "декабрь 2025 и декабрь 2026",
      "неделя с 29 декабря 2025 и неделя с 23 ноября 2026",
      "31 декабря 2025 и 24 декабря 2026",
      "3 квартал 2026 и 4 квартал 2026",
      "2025 и 2026",
    ]);
    expect(grouped({ column: "sana", period: "day" }, ...sides.day)).toEqual([
      "December 31, 2025 against December 24, 2026 (sana)",
      "2025-yil 31-dekabr va 2026-yil 24-dekabr solishtiruvi (sana)",
    ]);
    // Two months are not all the rows.
    const compared: Partial<AnalystCounted> = {
      groups: [{ column: "sana", period: "month" }], compared: ["2026-10", "2026-11"],
      whole: ["mahsulot"],
    };
    expect(line(compared)).toBe(
      "Calculated: sum of Сумма, October 2026 against November 2026 (sana); mahsulot: all",
    );
  });

  it("tells conditions on names", () => {
    expect(narrowed(condition("Тури", "text", "in", "Телефон", "Планшет"))).toEqual([
      "Тури: only “Телефон” and “Планшет”", "Тури: faqat “Телефон” va “Планшет”",
    ]);
    expect(narrowed(condition("tolov", "text", "ne", "nasiya"))).toEqual([
      "tolov: all but “nasiya”", "tolov: hammasi, “nasiya” kirmaydi",
    ]);
    expect(narrowed(condition("mahsulot", "text", "contains", "choy", "чай"))).toEqual([
      "mahsulot: with “choy” or “чай” in it", "mahsulot: ichida “choy” yoki “чай” bor",
    ]);
    expect(narrowed(condition("Мижоз", "text", "is_missing"))).toEqual([
      "Мижоз: empty", "Мижоз: bo'sh",
    ]);
    expect(narrowed(condition("Мижоз", "text", "not_missing"))).toEqual([
      "Мижоз: filled in", "Мижоз: to'ldirilgan",
    ]);
    const long = { ...condition("mahsulot", "text", "in", "a", "b", "c", "d", "e"), count: 60 };
    expect(narrowed(long)).toEqual([
      "mahsulot: only “a”, “b”, “c”, “d”, “e”, and 55 more",
      "mahsulot: faqat “a”, “b”, “c”, “d”, “e” va yana 55 ta",
    ]);
    // All must hold, so all are told.
    const two = [condition("a", "text", "in", "x"), condition("b", "text", "ne", "y")];
    expect(narrowed(...two)[0]).toBe("a: only “x”; b: all but “y”");
  });

  it("tells conditions on numbers, and leaves a year and a code as they are", () => {
    const summa = (op: Condition["op"], ...values: string[]) =>
      narrowed(condition("summa", "number", op, ...values));
    expect(summa("gt", "1000000")).toEqual([
      "summa: more than 1,000,000", "summa: 1 000 000 dan ko'p",
    ]);
    expect(summa("gte", "100000.5")).toEqual([
      "summa: at least 100,000.5", "summa: kamida 100 000,5",
    ]);
    expect(summa("lt", "50000")).toEqual(["summa: less than 50,000", "summa: 50 000 dan kam"]);
    expect(summa("lte", "0")).toEqual(["summa: at most 0", "summa: ko'pi bilan 0"]);
    expect(summa("between", "10000", "20000")).toEqual([
      "summa: from 10,000 to 20,000", "summa: 10 000 dan 20 000 gacha",
    ]);
    expect(narrowed(condition("Yil", "number", "in", "2026"))).toEqual([
      "Yil: only 2026", "Yil: faqat 2026",
    ]);
    expect(narrowed(condition("Yil", "number", "gte", "2025"))[0]).toBe("Yil: at least 2025");
    expect(narrowed(condition("Shtrix", "number", "in", "47800123456789012345"))[0]).toBe(
      "Shtrix: only 47800123456789012345",
    );
  });

  it("tells days as the table has them, wherever the reader is", () => {
    const days = (op: Condition["op"], ...values: string[]) =>
      narrowed(condition("Сана", "date", op, ...values));
    expect(days("between", "2026-12-01", "2026-12-31")).toEqual([
      "Сана: December 1 – 31, 2026", "Сана: 1 – 31-dekabr, 2026",
    ]);
    expect(days("between", "2026-10-01", "2026-12-31")).toEqual([
      "Сана: October 1 – December 31, 2026", "Сана: 1-oktabr – 31-dekabr, 2026",
    ]);
    expect(days("in", "2026-12-24")).toEqual([
      "Сана: only December 24, 2026", "Сана: faqat 24-dekabr, 2026",
    ]);
    expect(days("ne", "2026-12-24")[1]).toBe("Сана: hammasi, 24-dekabr, 2026 kirmaydi");
    expect(days("gte", "2026-12-01")).toEqual([
      "Сана: December 1, 2026 and later", "Сана: 1-dekabr, 2026 va undan keyin",
    ]);
    expect(days("lte", "2026-11-30")).toEqual([
      "Сана: November 30, 2026 and earlier", "Сана: 30-noyabr, 2026 va undan oldin",
    ]);
    expect(days("gt", "2026-12-01T18:30:00")).toEqual([
      "Сана: after December 1, 2026 at 6:30 PM",
      expect.stringMatching(/1-dekabr, 2026.*18:30 dan keyin$/),
    ]);
    expect(days("lt", "2026-12-01T00:00:00")[1]).toMatch(/1-dekabr, 2026.*00:00 dan oldin$/);
    for (const zone of ["Pacific/Honolulu", "Pacific/Kiritimati"]) {
      const counted = {
        ...NOTHING, conditions: [condition("Сана", "date", "between", "2026-12-01", "2026-12-31")],
      };
      const text = page(<CountedLine counted={counted} />, "en", zone).textContent;
      expect(plain(text)).toContain("December 1 – 31, 2026");
      cleanup();
    }
  });
});

const counted = { ...NOTHING, whole: ["Товар"] };
const TOTAL = {
  measures: [{ fn: "sum", column: 0 }], group_by: [], totals: [777], groups: [], group_count: 0,
};
const step = (over: object = {}) => ({
  n: 1, kind: "aggregate", operation: "aggregate", title: "Telephones sold on credit", why: "", status: "succeeded",
  columns: ["Сумма", "Тўлов"], names: [], issues: [], counted,
  result: { rows_used: 1, rows_total: 1, data: TOTAL },
  verification: {
    status: "verified", checks: [], dataset_sha256: "a", engine_version: "4",
    verifier_version: "2", duration_ms: 1, created_at: "2026-12-26T10:00:00Z",
  },
  ...over,
});

const shown = (answer: object, locale: Locale = "en") => {
  const message = { id: "m", role: "assistant", content: "x", answer } as unknown as AnalystMessage;
  const text = page(<AnswerView message={message} conversationId="c" latest />, locale).textContent;
  cleanup();
  return plain(text);
};
const answered = (over: object = {}, status = "verified") => ({
  status: "answered", steps: [step(over)], explanation: null, verification_status: status,
});

describe("the line on the page", () => {
  it("stands under the number", () => {
    for (const [locale, words] of [["en", en.analyst], ["uz", uz.analyst]] as const) {
      const text = shown(answered(), locale);
      const at = text.indexOf(`${words.countedDone}: `);
      expect(at).toBeGreaterThan(text.indexOf("777"));
      expect(text).not.toContain(words.columnsUsed);
    }
  });

  it("is there when no row matched, and when the numbers are hidden", () => {
    const nothing = { rows_used: 0, data: { totals: [null] } };
    const empty = shown(answered({ empty: true, result: nothing }));
    expect(empty).toContain("Calculated: sum of Сумма; all rows");
    const verification = { ...step().verification, status: "failed" };
    const failed = shown(answered({ result: null, verification }, "failed"));
    expect(failed).toContain("Calculated: sum of Сумма; all rows");
  });

  it("gives way to the names of the columns in an older answer", () => {
    for (const older of [{ counted: null }, { counted: undefined }]) {
      const text = shown(answered(older));
      expect(text).toContain(`${en.analyst.columnsUsed}: Сумма, Тўлов`);
      expect(text).not.toContain("Calculated");
    }
  });

  it("is in the plan too, before anything is counted", () => {
    const plan = (over: object) => ({
      status: "plan",
      plan: {
        status: "ready", question: "q", objective: "", state: "awaiting", columns: ["Сумма"],
        steps: [step({ status: undefined, expected_output: "table", ...over })],
        dataset: { name: "d", version: "original" }, validation: [], assumptions: [],
        limitations: [], needs_confirmation: true, confirmation_reason: "requested", choices: [],
      },
    });
    expect(shown(plan({}))).toContain("Will be calculated: sum of Сумма; all rows; Товар: all");
    expect(shown(plan({}), "uz")).toContain("Hisoblanadi: Сумма yig'indisi; hamma qatorlar");
    expect(shown(plan({ counted: null }))).toContain(`${en.analyst.columnsUsed}: Сумма, Тўлов`);
  });
});
