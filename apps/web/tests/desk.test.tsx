import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AskBox } from "@/components/ask-box";
import { Desk } from "@/components/desk/desk";
import english from "@/components/desk/sample/en.json";
import russian from "@/components/desk/sample/ru.json";
import uzbek from "@/components/desk/sample/uz.json";
import type { Dashboard } from "@dataanalix/shared-types";

import en from "../messages/en.json";
import ru from "../messages/ru.json";
import uz from "../messages/uz.json";

vi.mock("@/actions/analyst", () => ({ askAnalyst: vi.fn(async () => ({})) }));
// jsdom does not measure anything.
vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });

const LANGUAGES = {
  uz: { messages: uz, sample: uzbek },
  ru: { messages: ru, sample: russian },
  en: { messages: en, sample: english },
} as const;
type Language = keyof typeof LANGUAGES;

const FILE = { id: "a1", name: "Sales" };
const desk = (days: "7" | "30" | "90" | "all" = "all", language: Language = "en") =>
  structuredClone(LANGUAGES[language].sample[days]) as unknown as Dashboard;

function show(props: Partial<Parameters<typeof Desk>[0]> = {}, language: Language = "en") {
  return render(
    <NextIntlClientProvider
      locale={language}
      messages={LANGUAGES[language].messages}
      timeZone="Asia/Tashkent"
      onError={(problem) => {
        throw problem; // a message that is missing, or one without its number
      }}
    >
      <Desk dataset={FILE} first={desk("all", language)} query={{}} mode="home" {...props} />
    </NextIntlClientProvider>,
  );
}

const told = (language: Language, count: number) =>
  ({
    uz: `tannarxi yozilmagan ${count} ta savdosiz`,
    ru: `без ${count} продажи, у которых не указана себестоимость`,
    en: `without ${count} sales whose cost is not in the file`,
  })[language];
const page = () => document.body.textContent!.replace(/\u00a0|\u202f/g, " ");
const asked = () => vi.mocked(fetch).mock.calls.map(([, init]) => JSON.parse(String(init!.body)));
const answers = (body: unknown, ok = true) =>
  vi.mocked(fetch).mockImplementation(async () => Response.json(body, { status: ok ? 200 : 422 }));

beforeEach(() => {
  vi.stubGlobal("fetch", vi.fn());
  window.history.replaceState(null, "", "/dashboard?file=a1");
});
afterEach(cleanup);

describe("the desk of a file", () => {
  it.each(Object.keys(LANGUAGES) as Language[])("is told in one language only: %s", (language) => {
    for (const mode of ["home", "full"] as const) {
      show({ mode }, language);
      const words = LANGUAGES[language].messages.desk;
      expect(screen.getByRole("heading", { name: words.attention })).toBeTruthy();
      expect(page()).toContain(language === "en" ? "534,380,000" : "534 380 000");
      // A code that no language has words for would leave an empty line.
      for (const line of screen.getAllByRole("listitem")) expect(line.textContent).not.toBe("");
      const others = (Object.keys(LANGUAGES) as Language[]).filter((other) => other !== language);
      for (const other of others) {
        expect(page()).not.toContain(LANGUAGES[other].messages.desk.attention);
        expect(page()).not.toContain(LANGUAGES[other].messages.desk.panel_product);
      }
      cleanup();
    }
  });

  it("says first what loses money, and never more than four things on the home page", () => {
    show();
    const told = screen.getByRole("heading", { name: en.desk.attention }).closest("section")!;
    const lines = within(told).getAllByRole("listitem");
    expect(lines).toHaveLength(4);
    expect(lines[0].textContent).toContain("Umbrella");
    expect(fetch).not.toHaveBeenCalled(); // the answer came with the page
  });

  it("asks for the days that were chosen, and keeps them in the address", async () => {
    show();
    answers(desk("30"));
    fireEvent.click(screen.getByRole("button", { name: "30 days" }));
    await waitFor(() => expect(asked()).toEqual([{ days: 30 }]));
    expect(window.location.search).toBe("?file=a1&days=30");
    const total = desk("30").cards[0];
    await waitFor(() => expect(page()).toContain(total.value.toLocaleString("en")));
    expect(page()).toContain("37% more than in the 30 days before");
    // The report is made of the same days.
    const report = screen.getByRole("link", { name: en.desk.report }).getAttribute("href")!;
    expect(report).toContain(`from=${desk("30").window!.first}`);
  });

  it("shows everything for the bar that was pressed, until it is taken back", async () => {
    show({ mode: "full" });
    answers(desk());
    const branches = desk().panels.find((panel) => panel.id === "location")!;
    const label = branches.rows![0].label!;
    fireEvent.click(screen.getByRole("button", { name: new RegExp(`^${label}`) }));
    await waitFor(() =>
      expect(asked()).toEqual([{ filters: [{ column: branches.column, value: label }] }]),
    );
    fireEvent.click(await screen.findByRole("button", { name: en.desk.only.replace("{value}", label) }));
    await waitFor(() => expect(asked().at(-1)).toEqual({ filters: [] }));
  });

  it("fills up while a large file is still being calculated", async () => {
    const part = { ...desk(), complete: false, panels: [], insights: [] };
    vi.mocked(fetch)
      .mockImplementationOnce(async () => Response.json({ ...desk(), status: "preparing" }))
      .mockImplementationOnce(async () => Response.json(part))
      .mockImplementation(async () => Response.json(desk()));
    vi.useFakeTimers();
    try {
      show({ first: null });
      expect(page()).toContain(en.desk.loading);
      await act(() => vi.advanceTimersByTimeAsync(10));
      expect(page()).toContain(en.desk.preparing);
      await act(() => vi.advanceTimersByTimeAsync(1600));
      expect(page()).toContain("534,380,000");
      await act(() => vi.advanceTimersByTimeAsync(500));
      expect(page()).toContain("Umbrella");
      const calls = vi.mocked(fetch).mock.calls.length;
      await act(() => vi.advanceTimersByTimeAsync(10_000));
      expect(vi.mocked(fetch).mock.calls).toHaveLength(calls); // nothing is left to ask for
      expect(calls).toBe(3);
    } finally {
      vi.useRealTimers();
    }
  });

  it("says why it cannot be shown", async () => {
    const failed = { ...desk(), status: "failed" as const, complete: false };
    show({ first: { ...failed, error_code: "dashboard_empty" } });
    expect(screen.getByRole("alert").textContent).toBe(en.desk.failedEmpty);
    cleanup();
    show({ first: { ...failed, error_code: "dashboard_bad_columns" } });
    expect(screen.getByRole("alert").textContent).toBe(en.desk.failedColumns);
    cleanup();
    show({ first: null, problem: "unavailable" });
    expect(screen.getByRole("alert").textContent).toBe(en.errors.unavailable);
    answers(desk());
    fireEvent.click(screen.getByRole("button"));
    await waitFor(() => expect(page()).toContain("534,380,000"));
  });

  it("asks only about the columns it is not sure of, and remembers the person's word", async () => {
    show({ first: { ...desk(), unsure: ["amount"] } });
    expect(screen.getAllByRole("combobox")).toHaveLength(1);
    const chosen = screen.getByLabelText<HTMLSelectElement>(en.desk.role_amount);
    expect(chosen.value).toBe(String(desk().roles!.amount));
    fireEvent.change(chosen, { target: { value: "" } });
    answers({ ...desk(), chosen: ["amount"] });
    fireEvent.submit(chosen.closest("form")!);
    const said = { sheet: desk().sheet, columns: { amount: null }, filters: [] };
    await waitFor(() => expect(asked()).toEqual([{ ...said, remember: true }]));
    // It is kept once: what is asked after that only looks.
    fireEvent.click(screen.getByRole("button", { name: "30 days" }));
    await waitFor(() => expect(asked()).toHaveLength(2));
    expect(asked()[1]).toEqual({ ...said, days: 30 });
  });

  it("shows the other columns when asked to, and leaves to the site what nobody touched", async () => {
    const [amount, other] = [desk().roles!.amount!, desk().roles!.location!];
    show({ mode: "full", first: { ...desk(), unsure: ["amount"], chosen: ["product"] } });
    fireEvent.click(screen.getByRole("button", { name: en.desk.columnsMore }));
    expect(screen.getAllByRole("combobox")).toHaveLength(12);
    const goods = desk().roles!.product;
    fireEvent.change(screen.getByLabelText(en.desk.role_category), { target: { value: String(other) } });
    answers(desk());
    fireEvent.click(screen.getByRole("button", { name: en.desk.columnsApply }));
    await waitFor(() => expect(asked()).toHaveLength(1));
    expect(asked()[0].columns).toEqual({ amount, product: goods, category: other });
  });

  it("tells what was chosen, and gives the choice back to the site", async () => {
    show({ mode: "full", first: { ...desk(), chosen: ["amount", "cost"] } });
    expect(page()).toContain(`${en.desk.role_amount}, ${en.desk.role_cost}`);
    answers(desk());
    fireEvent.click(screen.getByRole("button", { name: en.desk.columnsForget }));
    await waitFor(() => expect(asked()).toEqual([{ remember: false, filters: [] }]));
    await waitFor(() => expect(page()).not.toContain(en.desk.columnsForget));
  });

  it.each([
    ["uz", "oktabr – dekabr", "2026-yil dekabr (2026-yil noyabr bilan solishtirganda)"],
    ["ru", "октябрь – декабрь", "Сравниваются: декабрь 2026 и ноябрь 2026"],
    ["en", "October – December", "December 2026, compared with November 2026"],
  ] as const)("names only months for a file that knows no days: %s", (language, window, compared) => {
    const found = desk("90", language);
    found.monthly = true;
    found.window = { first: "2026-10-01", last: "2026-12-31" };
    const movers = found.panels.find((panel) => panel.kind === "movers")!;
    movers.late = { first: "2026-12-01", last: "2026-12-31" };
    movers.early = { first: "2026-11-01", last: "2026-11-30" };
    show({ mode: "full", first: found }, language);
    expect(page()).toContain(window);
    expect(page()).toContain(compared);
  });

  it.each([
    ["uz", "1–26-dekabr", "28-noyabr – 26-dekabr"],
    ["ru", "1–26 декабря", "28 ноября – 26 декабря"],
    ["en", "December 1–26", "November 28 – December 26"],
  ] as const)("says the month of two days once: %s", (language, within, across) => {
    for (const [first, said] of [["2026-12-01", within], ["2026-11-28", across]]) {
      const found = desk("90", language);
      found.window = { first, last: "2026-12-26" };
      show({ first: found }, language);
      expect(page()).toContain(said);
      cleanup();
    }
  });

  it.each(Object.keys(LANGUAGES) as Language[])(
    "says under the sum which rows are not in it: %s",
    (language) => {
      const found = desk("all", language);
      const at = found.roles!.amount!;
      const words = { code: "not_number", sure: false, column: at, written: "qarz", count: 1234, names: [] };
      const spelling = { code: "spelling", sure: true, column: 1, written: "non", read: "Non", names: [] };
      found.notes = [words, spelling] as Dashboard["notes"];
      show({ first: found }, language);
      const sum = page().indexOf(language === "en" ? "534,380,000" : "534 380 000");
      const line = page().indexOf("qarz");
      expect(line).toBeGreaterThan(sum);
      expect(page()).toContain(language === "en" ? "1,234 rows" : "1 234");
      expect(page()).toContain(found.columns.find((column) => column.index === at)!.name);
      cleanup();
      // Without money there is no sum that they could be missing from.
      show({ first: { ...found, measure: "count" } }, language);
      expect(page()).not.toContain("qarz");
    },
  );

  it.each(Object.keys(LANGUAGES) as Language[])(
    "says of how many sales the profit is not known: %s",
    (language) => {
      show({}, language);
      expect(page()).not.toContain(told(language, 21));
      cleanup();
      const found = desk("all", language);
      found.cards = found.cards.map((card) =>
        card.id === "profit" ? { ...card, share: null, missing: 21 } : card,
      );
      show({ first: found }, language);
      expect(page()).toContain(told(language, 21));
    },
  );

  it("is only a picture on the first page of the site: nothing is asked", () => {
    const canned = Object.fromEntries((["7", "30", "90", "all"] as const).map((d) => [d, desk(d)]));
    show({ canned });
    fireEvent.click(screen.getByRole("button", { name: "7 days" }));
    expect(page()).toContain(desk("7").cards[0].value.toLocaleString("en"));
    expect(fetch).not.toHaveBeenCalled();
    expect(screen.queryByRole("link", { name: en.desk.report })).toBeNull();
  });
});

describe("the desk of a file kept in another way", () => {
  /** A list of goods without prices. */
  const inPieces = (language: Language): Dashboard => {
    const { cards, ...rest } = desk("all", language);
    return {
      ...rest,
      measure: "pieces",
      cards: [{ ...cards[0], id: "quantity", value: 4321, percent: null, before: null }],
      insights: [
        { code: "best_pieces", tone: "good", facts: { label: "Choy", value: 2100, percent: 48.6 } },
        { code: "forecast_pieces", tone: "info", facts: { value: 310, low: 250, high: 380 } },
      ],
    };
  };
  const byMonths = (language: Language, first: string, percent: number): Dashboard => {
    const whole = desk("all", language);
    return {
      ...whole,
      monthly: true,
      span: { first: "2026-01-01", last: "2026-06-30" },
      window: { first, last: "2026-06-30" },
      cards: [{ ...whole.cards[0], percent, before: 1000 }],
    };
  };

  it.each(Object.keys(LANGUAGES) as Language[])("tells goods without prices in pieces: %s", (language) => {
    const words = LANGUAGES[language].messages.desk;
    show({ first: inPieces(language) }, language);
    expect(screen.getByRole("heading", { name: new RegExp(`^${words.card_quantity}`) })).toBeTruthy();
    const said = page();
    expect(said).toContain("Choy");
    expect(said).toMatch(/49\s?%/);
    expect(said).not.toContain(words.card_sales);
    cleanup();

    show({ first: inPieces(language), mode: "full" }, language);
    fireEvent.click(screen.getAllByRole("button", { name: words.table })[0]);
    expect(screen.getAllByRole("columnheader", { name: words.head_quantity }).length).toBeGreaterThan(0);
  });

  it.each([
    ["en" as const, "12% more than in the 3 months before", "about the same as in the month before"],
    ["uz" as const, "oldingi 3 oydan 12% ko'p", "oldingi 1 oy bilan deyarli bir xil"],
    ["ru" as const, "на 12% больше, чем за предыдущие 3 месяца", "почти столько же, сколько за предыдущий месяц"],
  ])("speaks of months where the file has no days: %s", async (language, three, one) => {
    const { desk: words } = LANGUAGES[language].messages;
    show({ first: byMonths(language, "2026-04-01", 12) }, language);
    expect(page().replace(/ %/g, "%")).toContain(three);
    const names = { en: ["1 month", "3 months"], uz: ["1 oy", "3 oy"], ru: ["1 месяц", "3 месяца"] };
    const lengths = within(screen.getByRole("group", { name: words.period }));
    expect(lengths.getAllByRole("button").map((button) => button.textContent)).toEqual([
      ...names[language],
      words.all,
    ]);
    answers(byMonths(language, "2026-06-01", 0.4));
    fireEvent.click(lengths.getByRole("button", { name: names[language][0] }));
    await waitFor(() => expect(asked()).toEqual([{ days: 30 }]));
    await waitFor(() => expect(page()).toContain(one));
  });

  it("says which words under the days are not in the sum", () => {
    const first = desk();
    first.notes = [{ code: "skipped", sure: true, count: 3, written: "yo'q", names: [] }];
    show({ first });
    expect(page()).toContain("Under the days 3 cells have a word instead of a number, such as “yo'q”.");
  });

  it("offers questions that the file can answer, about the sheet that is shown", () => {
    const box = <AskBox datasetId="a1" />;
    const offered = () =>
      screen
        .getAllByRole("button")
        .filter((button) => button.getAttribute("name") === "question")
        .map((button) => button.textContent);
    const { example1, example2, example3, example3Count } = en.desk;

    show({ aside: box, first: { ...desk(), sheet: 2 } });
    expect(offered()).toEqual([example1, example2, example3]);
    const sheets = document.querySelectorAll<HTMLInputElement>('input[name="sheet"]');
    expect([...sheets].map((input) => input.value)).toEqual(["2", "2"]);
    cleanup();

    show({ aside: box, first: inPieces("en") });
    expect(offered()).toEqual([en.desk.example1Pieces, en.desk.example2Pieces, example3]);
    cleanup();

    show({ aside: box, first: { ...desk(), measure: "count", roles: {} } });
    expect(offered()).toEqual([example3Count]);
    cleanup();

    // The days are known and the goods are not: only what has an answer.
    show({ aside: box, first: { ...desk(), roles: { date: 0, amount: 4 } } });
    expect(offered()).toEqual([example2]);
  });
});
