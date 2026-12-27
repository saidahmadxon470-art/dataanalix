import { cleanup, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it } from "vitest";

import { AnalysisList } from "@/components/cards";
import type { AnalysisRunListItem } from "@dataanalix/shared-types";

import uz from "../messages/uz.json";

afterEach(cleanup);

const run = (operation: string): AnalysisRunListItem => ({
  id: operation,
  workspace_id: "w",
  dataset_id: "d",
  dataset_name: "Sales",
  project_id: "p",
  project_name: "Q4",
  operation,
  status: "succeeded",
  rows_used: 12,
  warnings: [],
  error_message: null,
  started_at: null,
  finished_at: null,
  created_at: "2026-12-15T00:00:00Z",
});

describe("history", () => {
  it("names each operation in the reader's language, and keeps a name it does not know", () => {
    render(
      <NextIntlClientProvider
        locale="uz"
        messages={uz}
        timeZone="UTC"
        formats={{ dateTime: { date: { dateStyle: "medium" } } }}
      >
        <AnalysisList runs={["trend", "clean", "later"].map(run)} />
      </NextIntlClientProvider>,
    );
    expect(screen.getByRole("link", { name: new RegExp(`^${uz.history.operations.trend}`) })).toBeTruthy();
    expect(screen.getByRole("link", { name: new RegExp(`^${uz.history.cleaning}`) })).toBeTruthy();
    expect(screen.getByRole("link", { name: /^later/ })).toBeTruthy();
    // Each run opens its own stored result.
    expect(screen.getAllByRole("link").map((l) => l.getAttribute("href"))).toEqual([
      "/history/trend",
      "/history/clean",
      "/history/later",
    ]);
  });
});
