import { cleanup, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it } from "vitest";

import { AnalysisList } from "@/components/cards";
import type { AnalysisRun } from "@dataanalix/shared-types";

import uz from "../messages/uz.json";

afterEach(cleanup);

const run = (operation: string): AnalysisRun => ({
  id: operation,
  workspace_id: "w",
  dataset_id: "d",
  operation,
  operation_version: "1",
  parameters: {},
  status: "succeeded",
  result: null,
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
        <AnalysisList runs={["trend", "clean", "later"].map(run)} datasets={new Map()} />
      </NextIntlClientProvider>,
    );
    expect(screen.getByRole("link", { name: uz.history.operations.trend })).toBeTruthy();
    expect(screen.getByRole("link", { name: uz.history.cleaning })).toBeTruthy();
    expect(screen.getByRole("link", { name: "later" })).toBeTruthy();
  });
});
