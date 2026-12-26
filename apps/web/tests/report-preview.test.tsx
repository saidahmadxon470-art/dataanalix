import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import { ReportPreview } from "@/components/report-preview";

import en from "../messages/en.json";

const show = (view: Parameters<typeof ReportPreview>[0]["view"]) =>
  render(
    <NextIntlClientProvider locale="en" messages={{ reports: en.reports }}>
      <ReportPreview view={view} />
    </NextIntlClientProvider>,
  );

describe("report preview", () => {
  it("draws a bar chart that starts at zero with a text label", () => {
    show({
      kind: "series",
      total_points: 3,
      points: [
        { label: "2026-01", value: 100 },
        { label: "2026-02", value: 50 },
        { label: "2026-03", value: null },
      ],
    });
    expect(screen.getByRole("img", { name: /3 periods/ })).toBeTruthy();
    expect(screen.getByText(/Highest: 100/)).toBeTruthy();
  });

  it("shows the top and bottom of a ranking with a missing label named", () => {
    show({
      kind: "ranking",
      top: [{ label: null, value: 1200, share: 60 }],
      bottom: [{ label: "Tea", value: 800, share: 40 }],
    });
    expect(screen.getByText("(empty)")).toBeTruthy();
    expect(screen.getByText("1,200")).toBeTruthy();
    expect(screen.getByText("Tea")).toBeTruthy();
  });

  it("shows what a day comes to, and over how many days", () => {
    show({ kind: "average_day", average: 1075523.255, days: 86 });
    expect(screen.getByText("Sales on an average day")).toBeTruthy();
    expect(screen.getByText("1,075,523.26")).toBeTruthy();
    expect(screen.getByText("86")).toBeTruthy();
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
