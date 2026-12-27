import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ReadingNotes } from "@/components/reading-notes";
import { ReportForm } from "@/components/report-form";
import type { ReadingNote, SalesColumnsGuess } from "@dataanalix/shared-types";

import en from "../messages/en.json";
import ru from "../messages/ru.json";
import uz from "../messages/uz.json";

const router = { replace: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router }));
vi.mock("@/actions/reports", () => ({ createReport: vi.fn(async () => ({})) }));

afterEach(() => {
  cleanup();
  router.replace.mockClear();
});

const guess = {
  status: "ready",
  sheet: 1,
  sheets: [
    { index: 1, name: "Sotuv" },
    { index: 4, name: "Kirim" },
  ],
  columns: [
    { index: 0, name: "Sana", type: "date" },
    { index: 1, name: "Summa", type: "integer" },
    { index: 2, name: "Tushum", type: "integer" },
  ],
  detected: { date: 0, amount: 1, product: null, category: null, location: null, quantity: null },
  amount_is_price: false,
  unsure: [],
  notes: [],
} satisfies SalesColumnsGuess;

function show(changed: Partial<SalesColumnsGuess> = {}, sheetChosen = false) {
  const { container } = render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      <ReportForm
        datasetId="d"
        guess={{ ...guess, ...changed }}
        sheetChosen={sheetChosen}
        defaultLanguage="en"
        asked={{}}
      />
    </NextIntlClientProvider>,
  );
  /** What the form would send. */
  return () => Object.fromEntries(new FormData(container.querySelector("form")!));
}

const amount = () => screen.getByLabelText(new RegExp(`^${en.reports.role_amount}`));
const confirm = () => screen.queryByRole("checkbox", { name: new RegExp(en.reports.confirm) });

describe("report form", () => {
  it("leaves the sheet and the columns to the server until they are changed", () => {
    const sent = show();
    expect(sent()).toMatchObject({ changed: "no", sheet: "", col_amount: "1", col_date: "0" });
    expect(confirm()).toBeNull();
    fireEvent.change(amount(), { target: { value: "2" } });
    // The columns are numbered within this sheet, so it is sent with them.
    expect(sent()).toMatchObject({ changed: "yes", sheet: "1", col_amount: "2" });
  });

  it("opens another sheet with its own columns", () => {
    expect(show({}, true)()).toMatchObject({ changed: "no", sheet: "1" });
    fireEvent.change(screen.getByLabelText("Sheet"), { target: { value: "4" } });
    expect(router.replace).toHaveBeenCalledWith("?sheet=4", { scroll: false });
    cleanup();
    show({ sheets: [guess.sheets[0]] });
    expect(screen.queryByLabelText("Sheet")).toBeNull();
  });

  it("asks to look at a column that is only the likeliest", () => {
    const sent = show({ unsure: ["amount"] });
    expect(screen.getByText(en.reports.columnUnsure)).toBeTruthy();
    fireEvent.click(confirm()!);
    expect(sent()).toMatchObject({ confirmed: "on" });
    fireEvent.change(amount(), { target: { value: "2" } }); // decided by the user
    expect(screen.queryByText(en.reports.columnUnsure)).toBeNull();
    expect(confirm()).toBeNull();
  });

  it("asks to look at a part of the file that was read by guess", () => {
    const note = {
      code: "number" as const,
      column: 1,
      written: "52.000",
      read: "52000",
      names: [],
    };
    show({ notes: [{ ...note, sure: true }] });
    expect(screen.getByText("Numbers in “Summa”: 52.000 was read as 52000.")).toBeTruthy();
    expect(confirm()).toBeNull();
    cleanup();
    show({ notes: [{ ...note, sure: false }] });
    expect(screen.getByText(/could mean another number/)).toBeTruthy();
    expect(confirm()).toBeTruthy();
  });

  it("warns of a price only while it is the one that is taken", () => {
    show({ amount_is_price: true });
    expect(screen.getByText(en.reports.priceNote)).toBeTruthy();
    fireEvent.change(amount(), { target: { value: "none" } });
    expect(screen.queryByText(en.reports.priceNote)).toBeNull();
    expect(screen.getByText(en.reports.noAmount)).toBeTruthy();
  });
});

describe("reading notes", () => {
  const codes = [
    "number", "date", "moment", "unclear", "not_number", "spelling", "carried", "title", "totals",
    "maybe_total", "joined", "multiplied", "sheet", "unfolded", "taken_as", "repeated", "skipped",
  ] satisfies ReadingNote["code"][];

  it.each([
    ["en" as const, en],
    ["uz" as const, uz],
    ["ru" as const, ru],
  ])("words every note in %s", (locale, messages) => {
    const facts = { column: 0, written: "52.000", read: "52000", count: 14, row: 7 };
    const names = ["Oktabr", "Noyabr"];
    for (const sure of [true, false]) {
      const { container } = render(
        <NextIntlClientProvider locale={locale} messages={messages} timeZone="Asia/Tashkent">
          <ReadingNotes
            notes={codes.map((code) => ({ code, sure, names, ...facts }))}
            columnName={() => "Summa"}
            sheetName="Sotuv"
          />
        </NextIntlClientProvider>,
      );
      const lines = [...container.querySelectorAll("li")].map((line) => line.textContent ?? "");
      expect(lines).toHaveLength(codes.length);
      for (const line of lines) {
        expect(line).not.toMatch(/[{}]|undefined|null/);
        expect(line.includes(messages.reading.check)).toBe(!sure);
      }
      expect(lines.join(" ")).toContain("Oktabr, Noyabr, +12");
      cleanup();
    }
  });
});
