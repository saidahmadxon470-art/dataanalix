import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";

import { CleaningWorkspace } from "@/components/cleaning-workspace";

import en from "../messages/en.json";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));

// jsdom has no modal dialogs.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  push.mockClear();
});

const column = (name: string, type: string, missing = 0, read_as: string | null = null) => ({
  name,
  type,
  read_as,
  missing,
  findings: [],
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
};

function show(preview: object, changed: object = {}) {
  const sent: { url: string; body: Record<string, unknown> }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url.endsWith("/profile")) {
        return Response.json({ ...profile, sheets: [{ ...profile.sheets[0], ...changed }] });
      }
      sent.push({ url, body: JSON.parse(String(init?.body)) });
      return url.endsWith("/preview")
        ? Response.json(preview)
        : Response.json({ dataset: { id: "new" }, run: null }, { status: 201 });
    }),
  );
  render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      <CleaningWorkspace datasetId="abc" datasetName="Sales" />
    </NextIntlClientProvider>,
  );
  return sent;
}

const choose = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const click = (name: string | RegExp) => fireEvent.click(screen.getByRole("button", { name }));

describe("cleaning workspace", () => {
  it("saves only after a preview and a confirmation", async () => {
    const sent = show({ status: "ready", token: "t".repeat(64), summary });
    await screen.findByText("Cleaning steps");
    expect(screen.queryByRole("button", { name: "Apply changes" })).toBeNull();

    choose("Operation", "drop_duplicates");
    click("Add step");
    click("Preview changes");
    await screen.findByText("3 → 2");
    expect(sent).toEqual([
      {
        url: "/api/datasets/abc/cleaning/preview",
        body: { sheet: 0, steps: [{ op: "drop_duplicates" }] },
      },
    ]);

    click("Apply changes");
    const dialog = await screen.findByRole("dialog", { hidden: true });
    expect(dialog.textContent).toContain("1 row is removed");
    expect(push).not.toHaveBeenCalled();
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Create cleaned dataset", hidden: true }),
    );
    await waitFor(() => expect(push).toHaveBeenCalledWith("/datasets/new"));
    expect(sent[1].body).toMatchObject({ token: "t".repeat(64), name: "Sales (cleaned)" });
  });

  it("drops the preview when the steps change, and names the step that failed", async () => {
    show({ status: "failed", error_code: "clean_wrong_type", failed_step: 0 });
    await screen.findByText("Cleaning steps");
    choose("Operation", "fill");
    choose("Column", "1");
    choose("Fill with", "mean");
    click("Add step");
    click("Preview changes");
    expect((await screen.findByRole("alert")).textContent).toBe(
      "Step 1: This step does not fit the column's type.",
    );
    click("Remove step 1");
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("adds a suggested step with one click and still asks for a preview", async () => {
    const sent = show({
      status: "ready",
      token: "t".repeat(64),
      summary: { ...summary, warnings: ["formula_text"], formula_cells: 2 },
    });
    await screen.findByText("Suggested for this file");
    expect(screen.getByText("1 row repeats an earlier one")).toBeTruthy();

    click("Add suggested step: Remove duplicate rows");
    expect(screen.queryByText("Suggested for this file")).toBeNull();
    expect(sent).toEqual([]);

    click("Preview changes");
    await screen.findByText(/2 cells start like a formula/);
    expect(sent[0].body.steps).toEqual([{ op: "drop_duplicates" }]);
  });

  it("does not suggest removing equal rows when nothing tells records apart", async () => {
    show({}, { key_column: null });
    await screen.findByText("Cleaning steps");
    expect(screen.queryByText("Suggested for this file")).toBeNull();
    // It is still there for someone who knows that they are copies, with a warning.
    choose("Operation", "drop_duplicates");
    expect(screen.getByText(/equal rows may be separate sales/)).toBeTruthy();
  });

  it("does not offer a column that is not in the file", async () => {
    show({}, { made: 2 });
    await screen.findByText("Cleaning steps");
    choose("Operation", "fill");
    const offered = within(screen.getByLabelText("Column")).getAllByRole("option");
    expect(offered.map((option) => option.textContent)).toEqual(["city", "sales"]);
  });

  it("makes the spaces that would be trimmed visible", async () => {
    const example = { row: 1, column: 0, before: " Buxoro  ", after: "Buxoro" };
    show({ status: "ready", token: "t".repeat(64), summary: { ...summary, changed_examples: [example] } });
    await screen.findByText("Cleaning steps");
    choose("Operation", "trim");
    click("Add step");
    click("Preview changes");
    const table = await screen.findByRole("table", { name: "Before and after (examples)" });
    expect(table.textContent).toContain("·Buxoro··");
  });

  it("offers only what fits the column", async () => {
    show({ status: "preparing" });
    await screen.findByText("Cleaning steps");
    choose("Operation", "fill");
    const methods = () =>
      [...screen.getByLabelText<HTMLSelectElement>("Fill with").options].map((o) => o.value);
    expect(methods()).toEqual(["value"]); // a text column
    choose("Column", "1");
    expect(methods()).toEqual(["value", "mean", "median"]);
    choose("Operation", "case");
    expect(screen.getAllByRole("checkbox")).toHaveLength(2); // only the text columns

    // Once its stand-ins are emptied, a column of numbers can be filled with their median.
    choose("Operation", "blank_placeholders");
    click("Add step");
    choose("Operation", "fill");
    choose("Column", "2");
    expect(methods()).toEqual(["value", "mean", "median"]);
  });
});
