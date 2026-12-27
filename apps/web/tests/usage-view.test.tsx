import { cleanup, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it } from "vitest";

import { LimitRow, MetricCard, ReachedList, fill, toneOf } from "@/components/usage-view";
import { formats, TIME_ZONE } from "@/i18n/formats";
import type { UsageLimit } from "@dataanalix/shared-types";

import en from "../messages/en.json";
import uz from "../messages/uz.json";

afterEach(cleanup);

const limit = (over: Partial<UsageLimit>): UsageLimit => ({
  metric: "ai_requests",
  period: "day",
  kind: "window",
  unit: "requests",
  used: 12,
  limit: 30,
  remaining: 18,
  resets_at: "2026-12-21T00:00:00+00:00",
  source: "plan",
  ...over,
});

const shown = (ui: ReactNode, locale: "en" | "uz" = "en") =>
  render(
    <NextIntlClientProvider
      locale={locale}
      messages={{ usage: (locale === "en" ? en : uz).usage }}
      timeZone={TIME_ZONE}
      formats={formats}
    >
      {ui}
    </NextIntlClientProvider>,
  );

describe("how full a limit is", () => {
  it("is a whole percent, capped, and full when the limit is zero", () => {
    expect(fill(0, 30)).toBe(0);
    expect(fill(15, 30)).toBe(50);
    expect(fill(30, 30)).toBe(100);
    expect(fill(45, 30)).toBe(100);
    expect(fill(1, 0)).toBe(100);
    expect(fill(null, 30)).toBeNull();
    expect(fill(5, null)).toBeNull();
  });

  it("warns from 80% and stops at 100%", () => {
    expect(toneOf(79, 100)).toBe("good");
    expect(toneOf(80, 100)).toBe("wait");
    expect(toneOf(99, 100)).toBe("wait");
    expect(toneOf(100, 100)).toBe("bad");
    expect(toneOf(5, null)).toBe("neutral");
  });
});

describe("one period of a limit", () => {
  it("says used, left and when it starts again (in Tashkent), with an accessible bar", () => {
    shown(<LimitRow item={limit({})} />);
    expect(screen.getByText("12 of 30")).toBeTruthy();
    expect(screen.getByText("18 left")).toBeTruthy();
    expect(screen.getByText(/Starts again on Dec 21, 2026, 5:00.AM/)).toBeTruthy();
    const bar = screen.getByRole("progressbar", { name: "Requests to the AI: Today" });
    expect(bar.getAttribute("aria-valuenow")).toBe("40");
    expect(bar.getAttribute("aria-valuetext")).toBe("40% used");
    expect(screen.queryByText("Used up")).toBeNull();
  });

  it("names a full limit in words, not only in colour", () => {
    shown(<LimitRow item={limit({ used: 30, remaining: 0 })} />);
    expect(screen.getByText("Used up")).toBeTruthy();
    expect(screen.getByText("0 left")).toBeTruthy();
  });

  it("warns when almost used up and marks a limit an administrator set", () => {
    shown(<LimitRow item={limit({ used: 25, remaining: 5, source: "override" })} />);
    expect(screen.getByText("Almost used up")).toBeTruthy();
    expect(screen.getByText("Set for you")).toBeTruthy();
  });

  it("writes sizes in bytes the readable way", () => {
    shown(
      <LimitRow
        item={limit({
          metric: "upload_bytes",
          unit: "bytes",
          used: 5 * 1024 * 1024,
          limit: 25 * 1024 * 1024,
          remaining: 20 * 1024 * 1024,
        })}
      />,
    );
    expect(screen.getByText("5 MB of 25 MB")).toBeTruthy();
    expect(screen.getByText("20 MB left")).toBeTruthy();
  });

  it("shows no bar and no limit when there is none", () => {
    shown(<LimitRow item={limit({ limit: null, remaining: null })} />);
    expect(screen.getByText("12 used, no limit")).toBeTruthy();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("shows a per-file cap as a size, with no counting", () => {
    shown(
      <LimitRow
        item={limit({
          metric: "file_bytes",
          period: "each",
          kind: "each",
          unit: "bytes",
          used: null,
          limit: 25 * 1024 * 1024,
          remaining: null,
          resets_at: null,
        })}
      />,
    );
    expect(screen.getByText("up to 25 MB")).toBeTruthy();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("is written in Uzbek with Uzbek numbers", () => {
    shown(<LimitRow item={limit({ used: 1234, limit: 20000, remaining: 18766 })} />, "uz");
    expect(screen.getByText(/ dan /)).toBeTruthy();
    expect(screen.getByText(/qoldi/)).toBeTruthy();
    expect(screen.getByText(/yangilanadi/)).toBeTruthy();
  });
});

describe("a metric and its explanation when stopped", () => {
  it("lists each period under one heading with its hint", () => {
    shown(
      <MetricCard
        metric="ai_requests"
        items={[limit({}), limit({ period: "month", used: 100, limit: 400, remaining: 300 })]}
      />,
    );
    expect(screen.getByRole("heading", { name: "Requests to the AI" })).toBeTruthy();
    expect(screen.getByText(/One question to the assistant/)).toBeTruthy();
    expect(screen.getByText("Today")).toBeTruthy();
    expect(screen.getByText("This month")).toBeTruthy();
  });

  it("says which limits stopped work, until when, and what to do about a total", () => {
    shown(
      <ReachedList
        items={[
          limit({ used: 30, remaining: 0 }),
          limit({
            metric: "projects",
            period: "total",
            kind: "total",
            unit: "items",
            used: 20,
            limit: 20,
            remaining: 0,
            resets_at: null,
          }),
        ]}
      />,
    );
    expect(screen.getByText(/Daily limit of 30\. It starts again on Dec 21, 2026, 5:00.AM\./)).toBeTruthy();
    expect(screen.getByText(/You have 20 already\. Delete one/)).toBeTruthy();
  });
});
