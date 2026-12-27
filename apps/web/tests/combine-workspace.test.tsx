import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CombineWorkspace } from "@/components/combine-workspace";

import en from "../messages/en.json";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  push.mockClear();
});

const t = en.combine;
const FILES = ["October", "November", "Costs"].map((name) => ({ id: name, name, rows: 10 }));
const part = (name: string) => ({ name, sheet: "", rows: 10, first: null, last: null });
const column = (name: string, by = "name", names: (string | null)[] = [name, name]) => ({
  name, type: "text", by, mixed: false, names,
});
const stacked = {
  mode: "stack",
  parts: [part("October"), part("November")],
  order: [0, 1],
  files: [[], []],
  columns: [column("Day"), column("Sum", "meaning", ["Sum", "Total"])],
  alike: true,
  rows: 16,
  repeated: { rows: 4, likely: true, dropped: 4 },
  names: ["Day", "Sum"],
  examples: [["2026-10-01", "8000"]],
};
const FIELDS = [{ name: "Good", type: "text" }, { name: "Cost", type: "integer" }, { name: "Maker", type: "text" }];
const lookedUp = {
  mode: "lookup",
  parts: [part("October"), part("Costs")],
  order: [0, 1],
  files: [FIELDS.slice(0, 1), FIELDS],
  columns: [column("Good")],
  alike: true,
  rows: 10,
  keys: [0, 0],
  add: [1, 2],
  found: { rows: 9, empty: 0, missing: 1, missing_names: ["Coffee"], missing_count: 1,
    unclear_names: ["Bread"], unclear_count: 1 },
  names: ["Good", "Cost", "Maker"],
  examples: [["Bread", null, "A"]],
};

function show(summary: object, chosen?: string) {
  const sent: { url: string; body: Record<string, unknown> }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
    sent.push({ url, body: JSON.parse(String(init.body)) });
    if (!url.endsWith("/preview")) return Response.json({ dataset: { id: "new" } }, { status: 201 });
    return sent.length === 1
      ? Response.json({ status: "preparing" })
      : Response.json({ status: "ready", summary });
  }));
  render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      <CombineWorkspace files={FILES} chosen={chosen} />
    </NextIntlClientProvider>,
  );
  return sent;
}
const tick = (name: RegExp) => fireEvent.click(screen.getByRole("checkbox", { name }));
const last = (sent: { body: Record<string, unknown> }[]) => sent[sent.length - 1];

describe("combining files", () => {
  it("asks for nothing before two files are chosen", () => {
    const sent = show(stacked, "October");
    expect(screen.getByText(t.pickTwo)).toBeTruthy();
    expect(sent).toEqual([]);
  });

  it("shows what was joined and what is there twice, and saves what is shown", async () => {
    const sent = show(stacked, "October");
    tick(/November/);
    expect(await screen.findByText("One file with 16 rows", {}, { timeout: 4000 })).toBeTruthy();
    expect(screen.getByText("Sum = Total")).toBeTruthy();
    expect(screen.getByText("4 rows are in two files")).toBeTruthy();
    expect((screen.getByRole("radio", { name: t.once }) as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: t.twice }));
    await waitFor(() => expect(last(sent).body.once).toBe(false));

    await waitFor(() =>
      expect((screen.getByRole("button", { name: /Save/ }) as HTMLButtonElement).disabled).toBe(false),
    );
    fireEvent.change(screen.getByLabelText(t.name), { target: { value: "Autumn" } });
    fireEvent.click(screen.getByRole("button", { name: /Save/ }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/datasets/new"));
    expect(last(sent)).toMatchObject({
      url: "/api/combinations",
      body: { datasets: ["October", "November"], mode: "stack", once: true, name: "Autumn" },
    });
  });

  it("says which names a list does not have and lets a column be left out", async () => {
    const sent = show(lookedUp, "October");
    tick(/Costs/);
    expect(await screen.findByText(/Coffee/, {}, { timeout: 4000 })).toBeTruthy();
    expect(screen.getByText(/Written in two ways.*Bread/)).toBeTruthy();
    tick(/Maker/);
    await waitFor(() => expect(last(sent).body.add).toEqual([1]));
    expect(last(sent).body).toMatchObject({ mode: "lookup", keys: [0, 0], order: [0, 1] });
  });

  it("forgets the choices when other files are chosen", async () => {
    const sent = show(lookedUp, "October");
    tick(/Costs/);
    await screen.findByText(/Coffee/, {}, { timeout: 4000 });
    tick(/Maker/);
    await waitFor(() => expect(last(sent).body.add).toEqual([1]));
    tick(/November/);
    await waitFor(() => expect(last(sent).body).toEqual({ datasets: ["October", "Costs", "November"] }));
  });
});
