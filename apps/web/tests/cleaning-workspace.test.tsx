import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CleaningWorkspace } from "@/components/cleaning-workspace";

import en from "../messages/en.json";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  push.mockClear();
});

const t = en.cleaning;
const column = (name: string, type: string, missing = 0, read_as: string | null = null) => ({
  name,
  type,
  read_as,
  missing,
  findings: [] as object[],
});

const profile = {
  status: "ready",
  sheets: [
    {
      name: "",
      rows: 3,
      duplicate_rows: 1,
      key_column: 0,
      made: null,
      columns: [column("city", "text"), column("sales", "integer", 1), column("price", "text", 0, "decimal")],
    },
  ],
};

const summary = {
  rows_before: 3,
  rows_after: 2,
  rows_removed: 1,
  rows_changed: 0,
  cells_changed: 0,
  steps: [{ op: "drop_duplicates", cells_changed: 0, rows_removed: 1 }],
  columns: [],
  changed_examples: [],
  removed_examples: [],
  warnings: [],
  formula_cells: 0,
  gaps: [] as object[],
};
const ready = { status: "ready", token: "t".repeat(64), summary };

/** `preview`: what the API answers to each list of changes. */
function show(preview: object | ((steps: { op: string }[]) => object), changed: object = {}) {
  const sent: { url: string; body: Record<string, unknown> }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url.endsWith("/profile")) {
        return Response.json({ ...profile, sheets: [{ ...profile.sheets[0], ...changed }] });
      }
      const body = JSON.parse(String(init?.body));
      if (body.steps.length) sent.push({ url, body }); // not the first look at the file
      if (!url.endsWith("/preview")) {
        return Response.json({ dataset: { id: "new" }, run: null }, { status: 201 });
      }
      return Response.json(typeof preview === "function" ? preview(body.steps) : preview);
    }),
  );
  render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      <CleaningWorkspace datasetId="abc" datasetName="Sales" />
    </NextIntlClientProvider>,
  );
  return sent;
}

const loaded = () => screen.findByText(t.yourself);
const choose = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));

describe("cleaning workspace", () => {
  it("mends what was found with one tap, shows the outcome and saves exactly that", async () => {
    const sent = show(ready);
    expect(await screen.findByText("1 row repeats an earlier one")).toBeTruthy();
    expect(screen.queryByRole("button", { name: t.apply })).toBeNull(); // nothing to save yet
    expect(sent).toEqual([]);

    click(t.doThis);
    await screen.findByText(t.impactTitle);
    expect(screen.queryByText(t.suggested)).toBeNull();
    expect(sent).toEqual([
      {
        url: "/api/datasets/abc/cleaning/preview",
        body: { sheet: 0, steps: [{ op: "drop_duplicates" }] },
      },
    ]);
    const figure = (label: string) => screen.getByText(label).nextElementSibling?.textContent;
    expect([figure(t.rowsBefore), figure(t.rowsAfter), figure(t.rowsRemoved)]).toEqual(["3", "2", "1"]);
    expect(push).not.toHaveBeenCalled();

    click(t.apply);
    await waitFor(() => expect(push).toHaveBeenCalledWith("/datasets/new"));
    expect(sent[1]).toEqual({
      url: "/api/datasets/abc/cleaning",
      body: {
        sheet: 0,
        steps: [{ op: "drop_duplicates" }],
        token: ready.token,
        name: "Sales (cleaned)",
      },
    });
  });

  it("mends everything that was found at once, or one thing of it", async () => {
    const spaces = { ...column("city", "text"), findings: [{ code: "surrounding_space", count: 4 }] };
    const sent = show(ready, { columns: [spaces, column("sales", "integer")] });
    expect(await screen.findByText("4 values have extra spaces")).toBeTruthy();
    click(t.addSuggested.replace("{step}", t.describe.drop_duplicates));
    await screen.findByText(t.impactTitle);
    click(t.doThis); // the one that is left
    await waitFor(() => expect(sent).toHaveLength(2));
    const trim = { op: "trim", columns: [0], collapse_spaces: false };
    expect(sent.map((s) => s.body.steps)).toEqual([
      [{ op: "drop_duplicates" }],
      [{ op: "drop_duplicates" }, trim],
    ]);
    cleanup();

    const all = show(ready, { columns: [spaces, column("sales", "integer")] });
    await screen.findByText("4 values have extra spaces");
    click(t.doAll);
    await screen.findByText(t.impactTitle);
    expect(all.map((s) => s.body.steps)).toEqual([[trim, { op: "drop_duplicates" }]]);
  });

  it("names the change that failed, and forgets the message once it is removed", async () => {
    show({ status: "failed", error_code: "clean_wrong_type", failed_step: 0 });
    await loaded();
    choose(t.operation, "fill");
    choose(t.column, "1");
    choose(t.method, "mean");
    click(t.addStep);
    expect((await screen.findByRole("alert")).textContent).toBe(
      `Number 1: ${en.errors.cleanWrongType}`,
    );
    expect(screen.queryByRole("button", { name: t.apply })).toBeNull();
    click("Remove number 1");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("never shows the outcome of an older list of changes", async () => {
    const answers: ((value: object) => void)[] = [];
    show({}, { columns: [column("city", "text"), column("sales", "integer")] });
    await loaded();
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise((resolve) => answers.push((body) => resolve(Response.json(body))))),
    );
    click(t.doThis);
    choose(t.operation, "trim");
    click(t.addStep);
    await waitFor(() => expect(answers).toHaveLength(2));
    answers[1]({ ...ready, summary: { ...summary, rows_after: 1 } });
    await screen.findByText(t.impactTitle);
    answers[0](ready);
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.getByText(t.rowsAfter).nextElementSibling?.textContent).toBe("1");
  });

  it("offers nothing to save when nothing changes, and warns of what Excel may run", async () => {
    show({ ...ready, summary: { ...summary, rows_after: 3, rows_removed: 0 } });
    await loaded();
    click(t.doThis);
    expect(await screen.findByText(t.nothingChanges)).toBeTruthy();
    expect(screen.queryByRole("button", { name: t.apply })).toBeNull();
    cleanup();

    show({ ...ready, summary: { ...summary, warnings: ["formula_text"], formula_cells: 2 } });
    await loaded();
    click(t.doThis);
    expect(await screen.findByText(/2 cells start like a formula/)).toBeTruthy();
  });

  it("does not suggest removing equal rows when nothing tells records apart", async () => {
    show({}, { key_column: null });
    expect(await screen.findByText(t.suggestedNone)).toBeTruthy();
    expect(screen.queryByText(t.suggested)).toBeNull();
    // It is still there for someone who knows that they are copies, with a warning.
    choose(t.operation, "drop_duplicates");
    expect(screen.getByText(/equal rows may be separate sales/)).toBeTruthy();
  });

  it("does not offer a column that is not in the file", async () => {
    show({}, { made: 2 });
    await loaded();
    choose(t.operation, "fill");
    const offered = within(screen.getByLabelText(t.column)).getAllByRole("option", { hidden: true });
    expect(offered.map((option) => option.textContent)).toEqual(["city", "sales"]);
  });

  it("makes the spaces that would be trimmed visible, and a cell without a value", async () => {
    const examples = [
      { row: 1, column: 0, before: " Buxoro  ", after: "Buxoro" },
      { row: 2, column: 1, before: "N/A", after: null },
    ];
    show({ ...ready, summary: { ...summary, changed_examples: examples } });
    await loaded();
    choose(t.operation, "trim");
    click(t.addStep);
    const table = await screen.findByRole("table", { name: t.examples });
    expect(table.textContent).toContain("·Buxoro··");
    expect(within(table).getByTitle(en.preview.null)).toBeTruthy();
  });

  it("offers only what fits the column", async () => {
    show({ status: "preparing" });
    await loaded();
    choose(t.operation, "fill");
    const methods = () =>
      [...screen.getByLabelText<HTMLSelectElement>(t.method).options].map((o) => o.value);
    const text = ["value", "typical", "frequent", "previous"];
    const numbers = ["value", "median", "mean", "typical", "frequent", "previous"];
    expect(methods()).toEqual(text);
    choose(t.column, "1");
    expect(methods()).toEqual(numbers);
    choose(t.operation, "case");
    expect(screen.getAllByRole("checkbox")).toHaveLength(2); // only the text columns

    // Once its stand-ins are emptied, a column of numbers can be filled with their median.
    choose(t.operation, "blank_placeholders");
    click(t.addStep);
    choose(t.operation, "fill");
    choose(t.column, "2");
    expect(methods()).toEqual(numbers);
  });

  const known = {
    column: 2,
    missing: 3,
    restored: 3,
    step: { op: "fill", column: 2, method: "quotient", of: [1, 0], value: null },
  };

  it("puts back what the file itself tells, with everything else, in one tap", async () => {
    const blank = { column: 0, missing: 2, restored: 0, step: null };
    const sent = show(
      (steps) => {
        const filled = steps.some((step) => step.op === "fill");
        return { ...ready, summary: { ...summary, gaps: filled ? [blank] : [known, blank] } };
      },
      { columns: [column("city", "text"), column("sales", "integer"), column("price", "decimal")] },
    );
    expect(await screen.findByText(/“price”: 3 empty cells are known/)).toBeTruthy();
    expect(screen.getByText("“price” = sales ÷ city")).toBeTruthy();
    expect(screen.getByText("“city”: 2 empty cells")).toBeTruthy();
    click(t.doAll);
    await waitFor(() => expect(sent).toHaveLength(2));
    expect(sent[1].body.steps).toEqual([{ op: "drop_duplicates" }, known.step]);
    await screen.findByText(t.impactTitle);
    expect(screen.queryByText(t.suggested)).toBeNull();
    expect(screen.getByText("“city”: 2 empty cells")).toBeTruthy(); // never filled by itself
  });

  it("does not call a cell unknown while N/A still hides what the file tells", async () => {
    const standIn = { ...column("sales", "text"), findings: [{ code: "placeholder", count: 1 }] };
    const blank = { column: 0, missing: 2, restored: 0, step: null };
    show({ ...ready, summary: { ...summary, gaps: [blank] } }, { columns: [column("city", "text"), standIn] });
    await screen.findByText(t.suggested);
    await waitFor(() => expect(screen.queryByText(t.previewing)).toBeNull());
    expect(screen.queryByText(t.gaps.title)).toBeNull();
    click(t.doAll);
    expect(await screen.findByText(t.gaps.title)).toBeTruthy();
  });

  it("leaves to the person what the file does not tell", async () => {
    const gaps = [0, 1].map((at) => ({ column: at, missing: 1, restored: 0, step: null, advised: null }));
    const sent = show(
      { ...ready, summary: { ...summary, gaps } },
      { duplicate_rows: 0, columns: [column("city", "text"), column("sales", "integer")] },
    );
    const choice = (name: string) =>
      screen.findByLabelText<HTMLSelectElement>(t.gaps.choose.replace("{column}", name));
    const names = [...(await choice("city")).options].map((option) => option.value);
    expect(names).toEqual(["", "unknown", "frequent", "previous", "drop"]);
    expect(screen.queryByText(t.suggestedNone)).toBeNull();
    await waitFor(async () => expect((await choice("city")).disabled).toBe(false));
    fireEvent.change(await choice("city"), { target: { value: "unknown" } });
    await waitFor(async () => expect((await choice("sales")).disabled).toBe(false));
    fireEvent.change(await choice("sales"), { target: { value: "drop" } });
    await waitFor(() => expect(sent).toHaveLength(2));
    expect(sent[1].body.steps).toEqual([
      { op: "fill", column: 0, method: "value", value: "Unknown", of: [] },
      { op: "drop_missing", columns: [1] },
    ]);
  });

  it("fills everything the analyst's way with one press, removing rows first", async () => {
    const gaps = (["unknown", "drop", null] as const).map((advised, at) => ({
      column: at, missing: 1, restored: 0, step: null, advised,
    }));
    const sent = show(
      { ...ready, summary: { ...summary, gaps } },
      { duplicate_rows: 0, columns: [column("city", "text"), column("sales", "integer"), column("code", "integer")] },
    );
    const all = () => screen.findByRole<HTMLButtonElement>("button", { name: t.gaps.all });
    await waitFor(async () => expect((await all()).disabled).toBe(false));
    fireEvent.click(await all());
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0].body.steps).toEqual([
      { op: "drop_missing", columns: [1] },
      { op: "fill", column: 0, method: "value", value: "Unknown", of: [] },
    ]);
  });
});
