import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { AnalystMessage } from "@dataanalix/shared-types";

import { AnswerView } from "@/components/answer-view";

import en from "../messages/en.json";
import uz from "../messages/uz.json";

vi.mock("@/actions/analyst", () => ({ confirmPlan: vi.fn() }));

afterEach(cleanup);

const show = (status: "clarification" | "unsupported", content: string, locale: "en" | "uz") =>
  render(
    <NextIntlClientProvider locale={locale} messages={locale === "en" ? en : uz} timeZone="UTC">
      <AnswerView
        message={{ id: "m", role: "assistant", content, answer: { status } } as unknown as AnalystMessage}
        conversationId="c"
        latest
      />
    </NextIntlClientProvider>,
  );

describe("a question that was not calculated", () => {
  it("shows what the model asked back", () => {
    show("clarification", "Which column holds the supplier?", "en");
    expect(screen.getByText("Which column holds the supplier?")).toBeTruthy();
  });

  // A real model asked back with an empty text, and the page showed only "-".
  it("tells the person what to do when the model said nothing", () => {
    for (const [locale, words] of [["en", en.analyst], ["uz", uz.analyst]] as const) {
      show("clarification", "-", locale);
      expect(screen.getByText(words.clarificationEmpty)).toBeTruthy();
      cleanup();
      show("unsupported", "-", locale);
      expect(screen.getByText(words.unsupportedEmpty)).toBeTruthy();
      expect(screen.queryByText("-")).toBeNull();
      cleanup();
    }
  });
});

const both = [["en", en.analyst], ["uz", uz.analyst]] as const;

const view = (answer: object, locale: "en" | "uz" = "en") =>
  render(
    <NextIntlClientProvider locale={locale} messages={locale === "en" ? en : uz} timeZone="UTC">
      <AnswerView
        message={
          { id: "m1", role: "assistant", content: "x", answer } as unknown as AnalystMessage
        }
        conversationId="c1"
        latest
      />
    </NextIntlClientProvider>,
  );

const option = (label: string, count = 1) => ({ label, count, every: count > 1 });
const channel = {
  column: "channel", written: "Onlayn", options: [option("online"), option("store")], more: 0,
};
const product = {
  column: "product", written: "choy", options: [option("Чай", 2), option("Чай Ахмад")], more: 40,
};

const asking = (choices: object[], over: object = {}) => ({
  status: "plan",
  plan: {
    status: "ready", question: "q", objective: "", state: "awaiting", columns: [], steps: [],
    dataset: { name: "d", version: "original" }, validation: [], assumptions: [], limitations: [],
    needs_confirmation: true, confirmation_reason: "name_missing", choices, ...over,
  },
});

const day = { per: "day", fn: "sum", column: 3, periods: 86, average: 1075523.2558139535 };

const calculated = (averages: object[], status = "verified") => ({
  status: "answered",
  steps: [
    {
      kind: "aggregate", title: "Sales by day", status: "succeeded", columns: [], names: [],
      result: { rows_used: 330, data: { totals: [92495000], groups: [], averages } },
      verification: {
        status, checks: [], dataset_sha256: "a", engine_version: "4", verifier_version: "2",
        duration_ms: 1, created_at: "2026-12-26T10:00:00Z",
      },
    },
  ],
  explanation: null, verification_status: status,
});

describe("an average day", () => {
  const told = (averages: object[], locale: "en" | "uz" = "en", status?: string) => {
    const { container } = view(calculated(averages, status), locale);
    const lines = [...container.querySelectorAll("li")].map((line) => line.textContent);
    cleanup();
    return lines.map((line) => line?.replace(/[\u00a0\u202f]/g, " "));
  };

  it("is told in words, also when the model said nothing", () => {
    expect(told([day])).toEqual(["An average day: 1,075,523.26 (over 86 days that have data)"]);
    expect(told([day], "uz")).toEqual([
      "Kuniga o'rtacha: 1 075 523,26 (ma'lumoti bor 86 kun bo'yicha)",
    ]);
    const counted = { ...day, fn: "count", column: null, average: 3.8372 };
    expect(told([counted])[0]).toContain("An average day: 3.84 rows (");
    expect(told([counted], "uz")[0]).toContain("Kuniga o'rtacha: 3,84 ta qator (");
  });

  it("says that the first and the last month may not be whole", () => {
    const month = { ...day, per: "month", periods: 3, average: 30831666.666 };
    expect(told([month])).toEqual([
      "An average month: 30,831,666.67 (over 3 months that have data; the first and the last may be incomplete)",
    ]);
    expect(told([month], "uz")).toEqual([
      "Oyiga o'rtacha: 30 831 666,67 (ma'lumoti bor 3 oy bo'yicha; birinchi va oxirgi oy to'liq bo'lmasligi mumkin)",
    ]);
    const week = { ...day, per: "week", periods: 1 };
    expect(told([week])[0]).toContain("(over 1 week that has data; it may be incomplete)");
    expect(told([week], "uz")[0]).toContain("(ma'lumoti bor 1 hafta bo'yicha; u to'liq");
  });

  it("is told for each branch, and for money and sales apart", () => {
    const lines = told([
      { ...day, key: ["Malika"], average: 607071.43 },
      { ...day, key: ["Malika"], fn: "count", column: null, average: 2 },
      { ...day, key: [null], average: 0.0125 },
    ]);
    expect(lines.map((line) => line?.split(" (")[0])).toEqual([
      "Malika: An average day: 607,071.43",
      "Malika: An average day: 2 rows",
      "–: An average day: 0.0125",
    ]);
  });

  it("is left to the table when it cannot be told apart, or when there are many", () => {
    expect(told([day, { ...day, column: 4 }])).toEqual([]);  // the sums of which column?
    const branches = (n: number) => Array.from({ length: n }, (_, i) => ({ ...day, key: [`B${i}`] }));
    expect(told(branches(10))).toHaveLength(10);
    expect(told(branches(11))).toEqual([]);
    expect(told([])).toEqual([]);
  });

  it("is told by the name of the column when pieces and money are both counted", () => {
    const answer = calculated([day, { ...day, column: 4, average: 12.5 }]);
    const [step] = answer.steps;
    const columns = [{ index: 3, name: "Foyda (Summa − Tannarx)" }, { index: 4, name: "Soni" }];
    const shown = { ...answer, steps: [{ ...step, result: { ...step.result, columns } }] };
    const lines = [...view(shown, "uz").container.querySelectorAll("li")].map((li) => li.textContent);
    expect(lines.map((line) => line?.replace(/[\u00a0\u202f]/g, " ").split(" (")[0])).toEqual([
      "Foyda: Kuniga o'rtacha: 1 075 523,26", "Soni: Kuniga o'rtacha: 12,5",
    ]);
  });

  it("is not told of prices, which nobody adds up", () => {
    const lines = (fns: string[]) => {
      const answer = calculated([day]);
      const [step] = answer.steps;
      const data = { ...step.result.data, measures: fns.map((fn) => ({ fn, column: 3 })) };
      const shown = { ...answer, steps: [{ ...step, result: { ...step.result, data } }] };
      const { container } = view(shown);
      const found = container.textContent!.includes("An average day");
      cleanup();
      return found;
    };
    expect([lines(["mean"]), lines(["mean", "sum"]), lines(["sum"])]).toEqual([false, true, true]);
  });

  it("comes first when it was asked for, and is not told twice", () => {
    const answer = (averages: object[]) => {
      const made = calculated(averages);
      const counted = { measures: [], groups: [], compared: [], conditions: [], whole: [], average: "day" };
      const data = { ...made.steps[0].result.data, group_by: [{ column: 1, period: null }, { column: 0, period: "day" }], measures: [{ fn: "sum", column: 3 }], group_count: 0 };
      const result = { rows_used: 330, data, columns: [{ index: 3, name: "Summa" }, { index: 1, name: "Filial" }] };
      return { ...made, steps: [{ ...made.steps[0], operation: "aggregate", counted, result }] };
    };
    const branch = (name: string, average: number, periods: number) => ({ ...day, key: [name], average, periods });
    const { container } = view(answer([branch("Chilonzor", 1540130.18, 169), branch("Onlayn", 851672.41, 116)]), "uz");
    const text = container.textContent!.replace(/[\u00a0\u202f]/g, " ");
    expect(text).toContain("Summa, kuniga o'rtacha");
    expect(text).toContain("Chilonzor (169 kun)");
    expect(text).toContain("1 540 130");
    expect(text).not.toContain("ma'lumoti bor 169 kun");
  });

  it("is not shown when the check failed", () => {
    expect(told([day], "en", "failed").join()).not.toContain("average day");
  });
});

describe("a name in the question that the table does not have", () => {
  it("is asked about, and every name offered is one press away", () => {
    for (const [locale, words] of both) {
      const { container } = view(asking([channel]), locale);
      expect(container.textContent).toContain("“channel”");
      expect(container.textContent).toContain("“Onlayn”");
      const button = screen.getByRole("button", { name: "store" }) as HTMLButtonElement;
      expect([button.type, button.name, button.value]).toEqual(["submit", "pick0", "1"]);
      expect(screen.getAllByRole("button")).toHaveLength(2);
      const form = new FormData(container.querySelector("form")!);
      expect(Object.fromEntries(form)).toEqual({ conversationId: "c1", messageId: "m1" });
      expect(screen.queryByText(words.runPlan)).toBeNull();
      cleanup();
    }
  });

  it("can stand for all the names with that word, and says how many are not shown", () => {
    view(asking([product]), "uz");
    expect(screen.getByRole("button", { name: "Nomida “Чай” bor hammasi (2 ta)" })).toBeTruthy();
    expect(screen.getByText(/yana 40 ta nom/)).toBeTruthy();
  });

  it("is one of several: they are answered together, and none is chosen for the person", () => {
    const { container } = view(asking([channel, product]));
    expect(container.querySelectorAll("fieldset")).toHaveLength(2);
    const radios = screen.getAllByRole("radio") as HTMLInputElement[];
    expect(radios.map((r) => [r.name, r.value, r.required, r.checked])).toEqual([
      ["pick0", "0", true, false],
      ["pick0", "1", true, false],
      ["pick1", "0", true, false],
      ["pick1", "1", true, false],
    ]);
    expect(screen.getAllByRole("button")).toHaveLength(1);
    expect(container.querySelector("button")!.textContent).toBe(en.analyst.calculate);

    // Pressed too early, it says what is missing, and no longer than it is missing.
    const form = container.querySelector("form")!;
    expect(form.checkValidity()).toBe(false);
    expect(radios.map((r) => r.validationMessage)).toEqual(Array(4).fill(en.validation.select));
    fireEvent.click(radios[1]);
    expect(form.checkValidity()).toBe(false);
    fireEvent.click(radios[2]);
    expect(form.checkValidity()).toBe(true);
    expect(new FormData(form).get("pick0") + "," + new FormData(form).get("pick1")).toBe("1,0");
  });

  it("is only told once it was answered, or left unanswered", () => {
    for (const [state, note] of [
      ["run", en.analyst.namePickedNote],
      ["skipped", en.analyst.nameSkippedNote],
    ]) {
      const { container } = view(asking([channel], { state }));
      expect(screen.getByText(note)).toBeTruthy();
      expect(container.textContent).toContain("“Onlayn”");
      expect(screen.queryAllByRole("button")).toHaveLength(0);
      cleanup();
    }
  });

  it("is asked under the plan when the plan was asked for first", () => {
    view(asking([channel], { confirmation_reason: "requested" }));
    expect(screen.getByText(en.analyst.planStatus)).toBeTruthy();
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["online", "store"]);
  });
});

describe("a name in the question that the table writes otherwise", () => {
  const read = (over: object) => ({
    column: "channel", written: "Online", found: ["online"], count: 1, every: false,
    picked: false, left_out: [], ...over,
  });
  const answered = (names: object[]) => ({
    status: "answered", plan: null, explanation: null, explanation_state: "off",
    verification_status: "verified",
    steps: [{ title: "Sales", status: "succeeded", columns: [], names, result: { data: {} } }],
  });

  it("is told beside the number, in both languages", () => {
    const names = [
      read({}),
      read({ written: "dokon", found: ["Do'kon", "ДЎКОН", "Dokon"], count: 5 }),
      read({ written: "telefon", found: ["Телефон", "Telefon"], count: 30, every: true }),
      read({ written: "do'kon", found: ["Do'kon"], left_out: ["ДЎКОН"] }),
    ];
    view(answered(names), "uz");
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "“Online” faylda: “online”",
      "“dokon” faylda: “Do'kon”, “ДЎКОН”, “Dokon” va yana 2 ta",
      "“telefon” faylda: nomida “Телефон”, “Telefon” bor 30 ta nom",
      "“do'kon” faylda: “Do'kon” Boshqacha yozilgani hisobga kirmadi: “ДЎКОН”",
    ]);
    cleanup();
    view(answered(names), "en");
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      "“Online” in the file: “online”",
      "“dokon” in the file: “Do'kon”, “ДЎКОН”, “Dokon” and 2 more",
      "“telefon” in the file: 30 names with “Телефон”, “Telefon” in them",
      "“do'kon” in the file: “Do'kon” Not counted, as it is written otherwise: “ДЎКОН”",
    ]);
  });
});
