import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it } from "vitest";

import { monthsOf, ReportDays, type Days } from "@/components/report-days";

import en from "../messages/en.json";

afterEach(cleanup);

const t = en.reports;
const FILE = { first: "2026-10-05", last: "2026-12-24" };

function show(known: Days | null, asked: Partial<Days> = {}) {
  const { container } = render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      <form>
        <ReportDays known={known} asked={asked} />
      </form>
    </NextIntlClientProvider>,
  );
  const form = container.querySelector("form")!;
  return {
    sent: () => Object.fromEntries(new FormData(form)),
    choose: (value: string) => fireEvent.change(screen.getByLabelText(t.days), { target: { value } }),
    offered: () => [...screen.getByLabelText<HTMLSelectElement>(t.days).options].map((o) => o.value),
  };
}

describe("the months of a file", () => {
  it("are whole months, the newest first", () => {
    expect(monthsOf(FILE)).toEqual([
      { month: "2026-12", first: "2026-12-01", last: "2026-12-31" },
      { month: "2026-11", first: "2026-11-01", last: "2026-11-30" },
      { month: "2026-10", first: "2026-10-01", last: "2026-10-31" },
    ]);
  });

  it("go over the end of a year, know February, and stop after twelve", () => {
    const months = monthsOf({ first: "2023-05-01", last: "2024-03-02" });
    expect(months[1]).toEqual({ month: "2024-02", first: "2024-02-01", last: "2024-02-29" });
    expect(months.at(-1)!.month).toBe("2023-05");
    expect(monthsOf({ first: "2020-01-01", last: "2026-01-31" })).toHaveLength(12);
  });
});

describe("the days of a report", () => {
  it("are those of the whole file until others are chosen", () => {
    const { sent, choose, offered } = show(FILE);
    expect(offered()).toEqual(["all", "2026-12", "2026-11", "2026-10", "last7", "last30", "own"]);
    expect(sent()).toEqual({});
    choose("2026-11");
    expect(sent()).toEqual({ first: "2026-11-01", last: "2026-11-30" });
    choose("last7");
    expect(sent()).toEqual({ first: "2026-12-18", last: "2026-12-24" });
    choose("last30");
    expect(sent()).toEqual({ first: "2026-11-25", last: "2026-12-24" });
    choose("all");
    expect(sent()).toEqual({});
  });

  it("can be the owner's own, inside what the file has", () => {
    const { sent, choose } = show(FILE);
    choose("own");
    expect(sent()).toEqual({ first: FILE.first, last: FILE.last });
    const from = screen.getByLabelText<HTMLInputElement>(t.daysFrom);
    const to = screen.getByLabelText<HTMLInputElement>(t.daysTo);
    fireEvent.change(from, { target: { value: "2026-12-01" } });
    fireEvent.change(to, { target: { value: "2026-12-10" } });
    expect(sent()).toEqual({ first: "2026-12-01", last: "2026-12-10" });
    expect([from.min, from.max, to.min, to.max]).toEqual([FILE.first, FILE.last, "2026-12-01", FILE.last]);
  });

  it("start as the desk showed them", () => {
    expect(show(FILE, { first: "2026-11-01", last: "2026-11-30" }).sent()).toEqual({
      first: "2026-11-01",
      last: "2026-11-30",
    });
    expect(screen.getByLabelText<HTMLSelectElement>(t.days).value).toBe("2026-11");
    cleanup();
    expect(show(FILE, { first: "2026-12-02", last: "2026-12-05" }).sent()).toEqual({
      first: "2026-12-02",
      last: "2026-12-05",
    });
    expect(screen.getByLabelText<HTMLSelectElement>(t.days).value).toBe("own");
  });

  it("offers only what a short file has, and no months when its days are not known", () => {
    expect(show({ first: "2026-12-01", last: "2026-12-05" }).offered()).toEqual(["all", "own"]);
    cleanup();
    expect(show(null).offered()).toEqual(["all", "own"]);
  });
});
