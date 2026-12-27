import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DataViewer } from "@/components/data-viewer";
import { visibleWindow } from "@/lib/table-window";

import en from "../messages/en.json";

const router = { refresh: vi.fn() };
vi.mock("next/navigation", () => ({ useRouter: () => router }));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const ready = {
  status: "ready",
  sheets: [""],
  columns: [
    { name: "city", type: "text" },
    { name: "", type: "integer" },
  ],
  rows: [
    { n: 1, values: ["Tashkent", ""] },
    { n: 2, values: [null, "80"] },
  ],
  total_rows: 120,
  matched_rows: 120,
  page: 1,
  limit: 50,
};

function show(...answers: object[]) {
  const fetch = vi.fn(async () => Response.json(answers.length > 1 ? answers.shift() : answers[0]));
  vi.stubGlobal("fetch", fetch);
  render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      <DataViewer datasetId="abc" counted={false} />
    </NextIntlClientProvider>,
  );
  const asked = () => (fetch.mock.calls.at(-1) as unknown as [string])[0];
  return { fetch, asked };
}

describe("data viewer", () => {
  it("shows rows, types, and tells NULL from an empty field", async () => {
    show(ready);
    expect(await screen.findByText("Tashkent")).toBeTruthy();
    expect(screen.getByTitle(en.preview.null)).toBeTruthy();
    expect(screen.getByText("empty")).toBeTruthy();
    expect(screen.getAllByText("Column 2").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Whole number").length).toBeGreaterThan(0);
    expect(screen.getByText("120 rows, 2 columns")).toBeTruthy();
    expect(router.refresh).toHaveBeenCalledOnce();
  });

  it("asks the server to sort, page and search", async () => {
    const { asked } = show(ready);
    const header = () => screen.getByRole("button", { name: /city/ });

    fireEvent.click(await screen.findByRole("button", { name: /city/ }));
    await waitFor(() => expect(asked()).toContain("sort=0&order=asc"));
    expect(header().closest("th")?.getAttribute("aria-sort")).toBe("ascending");
    fireEvent.click(header());
    await waitFor(() => expect(asked()).toContain("order=desc"));
    fireEvent.click(header());
    await waitFor(() => expect(asked()).not.toContain("sort="));

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(asked()).toContain("page=2"));
    fireEvent.change(screen.getByRole("searchbox"), { target: { value: "tash" } });
    await waitFor(() => expect(asked()).toContain("page=1&limit=50&sheet=0&search=tash"), {
      timeout: 2000,
    });
  });

  it("tells how the file was read, and opens what is worth a look", async () => {
    const title = { code: "title", sure: true, count: 2 };
    const guess = { code: "number", sure: false, column: 1, written: "52.000", read: "52000" };
    const summary = () => screen.findByText("How the file was read");

    show({ ...ready, notes: [title] });
    expect((await summary()).closest("details")?.open).toBe(false);
    expect(screen.getByText("2 lines above the table left out.")).toBeTruthy();
    cleanup();

    show({ ...ready, notes: [title, guess], made: 1 });
    expect((await summary()).closest("details")?.open).toBe(true);
    expect(screen.getByText(/numbers in “Column 2”. 52.000 was read as 52000/)).toBeTruthy();
    expect(screen.getByText(en.preview.made)).toBeTruthy(); // in the header of that column
    cleanup();

    show(ready);
    await screen.findByText("Tashkent");
    expect(screen.queryByText("How the file was read")).toBeNull();
  });

  it("waits while the file is being prepared", async () => {
    const { fetch } = show({ status: "preparing" }, ready);
    expect(await screen.findByText(en.preview.preparing)).toBeTruthy();
    expect(await screen.findByText("Tashkent", {}, { timeout: 4000 })).toBeTruthy();
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("says why a file cannot be shown, and can try again", async () => {
    const { fetch } = show({ status: "failed", error_code: "not_utf8" });
    expect((await screen.findByRole("alert")).textContent).toContain(en.errors.notUtf8);
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
  });

  it("puts only a few of a thousand columns on the page", async () => {
    const columns = Array.from({ length: 1000 }, (_, i) => ({ name: `c${i}`, type: "text" }));
    show({ ...ready, columns, rows: [{ n: 1, values: columns.map((c) => c.name) }] });
    await screen.findByRole("table");
    expect(screen.getAllByRole("separator").length).toBeLessThan(15);
  });
});

describe("visibleWindow", () => {
  const sizes = Array.from({ length: 100 }, () => 10);

  it("keeps what is in view, a margin, and the space around it", () => {
    expect(visibleWindow(sizes, 0, 50, 2)).toEqual({ start: 0, end: 7, before: 0, after: 930 });
    expect(visibleWindow(sizes, 500, 50, 2)).toEqual({ start: 48, end: 57, before: 480, after: 430 });
    expect(visibleWindow(sizes, 9999, 50, 2)).toEqual({ start: 98, end: 100, before: 980, after: 0 });
    expect(visibleWindow([], 0, 50, 2)).toEqual({ start: 0, end: 0, before: 0, after: 0 });
  });
});
