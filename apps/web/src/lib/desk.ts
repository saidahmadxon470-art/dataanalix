/** The desk of a file: what the browser asks for, and small rules for showing the answer. */
import type { Dashboard, DashboardInsight, DashboardPanel, DashboardRequest } from "@dataanalix/shared-types";

import { apiErrorKey, type ErrorKey } from "./api-errors";

/** Lengths of time an owner thinks in. Those as long as the file itself are not offered. */
export const PERIODS = [1, 7, 30, 90] as const;
const MONTH = 30.4; // days

export const ROLES = [
  "date",
  "amount",
  "product",
  "quantity",
  "category",
  "location",
  "payment",
  "receipt",
  "cost",
  "profit",
  "seller",
  "customer",
] as const;
export type Role = (typeof ROLES)[number];

export type DeskQuery = Partial<DashboardRequest>;

export async function askDesk(
  id: string,
  query: DeskQuery,
  stop?: AbortSignal,
): Promise<{ desk: Dashboard } | { problem: ErrorKey }> {
  try {
    const response = await fetch(`/api/datasets/${id}/dashboard`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(query),
      signal: stop,
    });
    const answer = await response.json().catch(() => null);
    if (!response.ok) return { problem: apiErrorKey(String(answer?.error?.code ?? "")) };
    return { desk: answer };
  } catch {
    return { problem: "unavailable" };
  }
}

export const isDay = (value: unknown): value is string =>
  typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);

/** What the address asks for: `?days=30`, or `?from=2026-12-01&to=2026-12-24`. */
export function queryOf(one: (name: string) => string): DeskQuery {
  const days = Number.parseInt(one("days"), 10);
  const [first, last] = [one("from"), one("to")];
  if (isDay(first) || isDay(last)) {
    const wrong = isDay(first) && isDay(last) && first > last;
    return wrong ? {} : { first: isDay(first) ? first : null, last: isDay(last) ? last : null };
  }
  return days >= 1 && days <= 3660 ? { days } : {};
}

/** The other way round, for the address bar and for links. */
export function addressOf({ days, first, last }: DeskQuery): Record<string, string> {
  if (days) return { days: String(days) };
  return { ...(first && { from: first }), ...(last && { to: last }) };
}

const daysBetween = (first: string, last: string) =>
  Math.round((Date.parse(last) - Date.parse(first)) / 86_400_000) + 1;

/** How many days the file covers, and how many are shown. */
export const lengthOf = (dates: { first: string; last: string } | null | undefined) =>
  dates ? daysBetween(dates.first, dates.last) : 0;

export const inMonths = (days: number) => Math.max(Math.round(days / MONTH), 1);

/** What a shop owner should read first: what loses money, then what to do, then what is so. */
const ORDER = [
  "loss",
  "asleep",
  "down",
  "mover_down",
  "best",
  "best_pieces",
  "forecast",
  "forecast_pieces",
  "up",
  "mover_up",
  "weekday",
  "margin",
  "pareto",
  "unusual_low",
  "unusual_high",
  "same",
];

/**
 * The findings in the order they matter. Where the big figure already says how it compares with
 * the days before, a second sentence about the same would only confuse.
 */
export function findings(desk: Dashboard, most: number): DashboardInsight[] {
  const compared = desk.cards[0]?.percent != null;
  return desk.insights
    .filter(({ code }) => ORDER.includes(code))
    .filter(({ code }) => !(compared && ["up", "down", "same"].includes(code)))
    .sort((a, b) => ORDER.indexOf(a.code) - ORDER.indexOf(b.code))
    .slice(0, most);
}

const QUESTIONS = {
  money: { goods: "example1", months: "example2", last: "example3" },
  pieces: { goods: "example1Pieces", months: "example2Pieces", last: "example3" },
  count: { goods: "example1Count", months: "example2Count", last: "example3Count" },
} as const;
type Asked = (typeof QUESTIONS)[keyof typeof QUESTIONS];
export type Question = Asked[keyof Asked];

/** Questions to begin with, which this file has the columns for. */
export function questions({ measure, roles }: Dashboard): Question[] {
  const { goods, months, last } = QUESTIONS[measure ?? "count"];
  const named = roles?.product != null;
  return [
    ...(named ? [goods] : []),
    ...(roles?.date != null ? [months] : []),
    ...(named || measure === "count" ? [last] : []),
  ];
}

export const panelOf = (desk: Dashboard, id: string): DashboardPanel | undefined =>
  desk.panels.find((panel) => panel.id === id);

/** Round steps for the axis of a chart: a few lines from under the least value to above the most. */
export function ticks(top: number, bottom = 0): number[] {
  const [most, least] = [Math.max(top, 0), Math.min(bottom, 0)];
  if (!(most > least)) return [0, 1];
  const rough = (most - least) / 3;
  const size = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((n) => n * size).find((n) => n >= rough)!;
  const first = Math.floor(least / step);
  const last = Math.ceil(most / step);
  return Array.from({ length: last - first + 1 }, (_, n) => (first + n) * step);
}

/** At most `most` positions spread evenly over a line of points, both ends among them. */
export function spread(count: number, most: number): number[] {
  if (count <= most) return Array.from({ length: count }, (_, at) => at);
  const step = (count - 1) / (most - 1);
  return Array.from({ length: most }, (_, at) => Math.round(at * step));
}
