import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DataProfile } from "@/components/data-profile";

import en from "../messages/en.json";
import ru from "../messages/ru.json";
import uz from "../messages/uz.json";

const MESSAGES = { en, ru, uz };

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const column = {
  name: "city",
  type: "text",
  read_as: null,
  missing: 0,
  missing_percent: 0,
  nulls: 0,
  empties: 0,
  blanks: 0,
  unique: 2,
  top: [{ value: "Buxoro", count: 3 }],
  numeric: null,
  date: null,
  excluded: 0,
  findings: [] as object[],
  unchecked: [],
  text_bytes: 24,
};

const sales = {
  ...column,
  name: "sales",
  read_as: "integer",
  missing: 1,
  missing_percent: 25,
  empties: 1,
  top: [],
  excluded: 1,
  numeric: { count: 2, min: "10", max: "30", mean: 20, median: 20, stddev: 14.142135 },
  findings: [
    { code: "high_missing", count: 1, percent: 25, examples: [] },
    {
      code: "mixed_type",
      count: 1,
      percent: 25,
      expected: "integer",
      examples: [{ row: 3, value: "ten" }],
    },
  ],
};

const sheet = {
  name: "",
  rows: 4,
  cells: 8,
  text_bytes: 48,
  missing_cells: 1,
  complete_percent: 87.5,
  duplicate_rows: 1,
  duplicate_percent: 25,
  duplicate_sets: 1,
  duplicate_examples: [2],
  key_column: 0 as number | null,
  made: null,
  columns: [column, sales],
};

const show = (...answers: object[]) => showIn("en", ...answers);

function showIn(language: keyof typeof MESSAGES, ...answers: object[]) {
  const fetch = vi.fn(async () => Response.json(answers.length > 1 ? answers.shift() : answers[0]));
  vi.stubGlobal("fetch", fetch);
  render(
    <NextIntlClientProvider locale={language} messages={MESSAGES[language]} timeZone="Asia/Tashkent">
      <DataProfile datasetId="abc" sizeBytes={2048} />
    </NextIntlClientProvider>,
  );
  return fetch;
}

describe("data profile", () => {
  it("says that equal rows may be equal sales when nothing tells records apart", async () => {
    show({ status: "ready", sheets: [{ ...sheet, key_column: null }] });
    expect(await screen.findByText(en.profile.duplicatesUsual)).toBeTruthy();
    cleanup();
    show({ status: "ready", sheets: [sheet] });
    expect(await screen.findByText(/repeats an earlier row/)).toBeTruthy();
    expect(screen.queryByText(en.profile.duplicatesUsual)).toBeNull();
  });

  it("shows the overview, statistics and each finding with its rule", async () => {
    show({ status: "preparing" }, { status: "ready", sheets: [sheet] });
    expect(await screen.findByText(en.profile.preparing)).toBeTruthy();
    expect(await screen.findByText("87.5%", {}, { timeout: 4000 })).toBeTruthy();
    expect(screen.getByText("1", { selector: "dd" })).toBeTruthy();
    expect(screen.getByText(/almost all is of the kind “Whole number”, but 1 cell is not/)).toBeTruthy();
    expect(screen.getByText('row 3: "ten"')).toBeTruthy();
    expect(screen.getByText("Much is empty")).toBeTruthy();
    expect(screen.getByText("14.14")).toBeTruthy();
    expect(screen.getByText("Buxoro")).toBeTruthy();
    expect(screen.getByText(/1 other cell left out/)).toBeTruthy();
  });

  it.each([
    ["en", "June 3, 2026", "June 28, 2026, 09:05"],
    ["uz", "2026-yil 3-iyun", "2026-yil 28-iyun, 09:05"],
    ["ru", "3 июня 2026", "28 июня 2026, 09:05"],
  ] as const)("writes days in words, and how the file writes them: %s", async (language, ...days) => {
    const date = {
      min: "2026-06-03T00:00:00",
      max: "2026-06-28T09:05:00",
      formats: ["DD.MM.YYYY", "YYYY-MM-DD HH:MM"],
    };
    const when = { ...column, name: "date", read_as: "datetime", top: [], date };
    showIn(language, { status: "ready", sheets: [{ ...sheet, columns: [when] }] });
    expect(await screen.findByText("28.06.2026; 2026-06-28 09:05")).toBeTruthy();
    for (const day of days) expect(document.body.textContent).toContain(day);
  });

  it("switches sheets and says when one is empty", async () => {
    const empty = { ...sheet, name: "Nothing", columns: [], rows: 0 };
    show({ status: "ready", sheets: [{ ...sheet, name: "Sales" }, empty] });
    fireEvent.change(await screen.findByRole("combobox"), { target: { value: "1" } });
    expect(screen.getByText(en.profile.emptySheet)).toBeTruthy();
  });

  it("keeps a very wide file short until asked", async () => {
    const columns = Array.from({ length: 120 }, (_, i) => ({ ...column, name: `c${i}` }));
    show({ status: "ready", sheets: [{ ...sheet, columns }] });
    const more = await screen.findByRole("button", { name: "Show all (120)" });
    expect(screen.getAllByRole("rowheader")).toHaveLength(50);
    fireEvent.click(more);
    expect(screen.getAllByRole("rowheader")).toHaveLength(120);
  });

  it("says why a file cannot be analysed, and can try again", async () => {
    const fetch = show({ status: "failed", error_code: "malformed_csv" });
    expect((await screen.findByRole("alert")).textContent).toContain(en.errors.malformedCsv);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
  });
});
