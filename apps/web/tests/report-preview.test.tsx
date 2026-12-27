import { cleanup, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ReportPreview } from "@/components/report-preview";

import en from "../messages/en.json";

afterEach(cleanup);

// jsdom does not measure anything.
vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });

const show = (view: Parameters<typeof ReportPreview>[0]["view"], days = {}) =>
  render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      <ReportPreview view={view} {...days} />
    </NextIntlClientProvider>,
  );

describe("report preview", () => {
  const months = (...values: (number | null)[]) => ({
    kind: "series" as const,
    total_points: values.length,
    points: values.map((value, n) => ({ label: `2026-0${n + 1}`, value })),
  });

  it("draws a line over time, and says it in words too", () => {
    show(months(100, 50, 75, null));
    const line = screen.getByRole("img", { name: /^A line chart, January 2026 – March 2026/ });
    expect(line.getAttribute("aria-label")).toContain("The most: 100 (January 2026)");
    expect(line.getAttribute("aria-label")).toContain("The least: 50 (February 2026)");
  });

  it("draws bars when two points would make no line", () => {
    show(months(100, 50));
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.getByText("January 2026")).toBeTruthy();
  });

  it("sets chosen days beside the time before them", () => {
    show(
      { kind: "before", first: "2026-10-01", last: "2026-10-31", value: 800, now: 1200, percent: 50 },
      { now: "November 2026", before: "October 2026" },
    );
    const text = document.body.textContent!;
    expect(text.indexOf("November 2026")).toBeLessThan(text.indexOf("October 2026"));
    expect(text).toContain("1,200");
    expect(text).toContain("800");
  });

  it("shows the top of a ranking with a missing label named, and the bottom of a long one", () => {
    const top = [{ label: null, value: 1200, share: 60 }];
    const bottom = [{ label: "Tea", value: 8, share: 0.4 }];
    show({ kind: "ranking", top, bottom });
    expect(screen.getByText(en.desk.empty)).toBeTruthy();
    expect(screen.getByText("1,200")).toBeTruthy();
    expect(screen.queryByText("Tea")).toBeNull();
    cleanup();
    const many = Array.from({ length: 6 }, (_, n) => ({ label: `Good ${n}`, value: 100 - n }));
    show({ kind: "ranking", top: many, bottom });
    expect(screen.getByText(en.reports.preview.lowest)).toBeTruthy();
    expect(screen.getByText("Tea")).toBeTruthy();
  });

  it("shows what a day comes to, and over how many days", () => {
    show({ kind: "average_day", average: 1075523.255, days: 86 });
    expect(screen.getByText("Sales on an average day")).toBeTruthy();
    expect(screen.getByText("1,075,523")).toBeTruthy();
    expect(screen.getByText("86")).toBeTruthy();
  });

  it("tells what part of all sales a shop brought, where that is known", () => {
    const rows = [{ key: ["Chilonzor"], values: [300], shares: [75] }, { key: ["Onlayn"], values: [100], shares: [null] }];
    const { container } = show({ kind: "groups", group_count: 2, rows });
    expect(container.textContent).toContain("Chilonzor30075%");
    expect(container.textContent).toMatch(/Onlayn100(?!\d*%)/);
  });

  it("never renders markup from a label", () => {
    const { container } = show({
      kind: "groups",
      group_count: 1,
      rows: [{ key: ["<img src=x onerror=alert(1)>"], values: [5] }],
    });
    expect(container.querySelector("img")).toBeNull();
  });
});
