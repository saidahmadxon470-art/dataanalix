import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Desk } from "@/components/desk/desk";
import english from "@/components/desk/sample/en.json";
import russian from "@/components/desk/sample/ru.json";
import uzbek from "@/components/desk/sample/uz.json";
import type { Dashboard, DashboardWhy, DayNote } from "@dataanalix/shared-types";

import en from "../messages/en.json";
import ru from "../messages/ru.json";
import uz from "../messages/uz.json";

vi.stubGlobal("ResizeObserver", class { observe() {} disconnect() {} });
afterEach(cleanup);

const LANGUAGES = { en: [en, english], uz: [uz, uzbek], ru: [ru, russian] } as const;
type Language = keyof typeof LANGUAGES;
const NOTE: DayNote = { first: "2026-12-10", last: "2026-12-14", text: "Repairs" };

const row = (label: string, value: number, before: number) => ({
  label, value, before, effect: value - before, is_new: before === 0, is_gone: value === 0,
});
const why: DashboardWhy = {
  late: { first: "2026-12-08", last: "2026-12-14" },
  early: { first: "2026-12-01", last: "2026-12-07" },
  value: 420000,
  before: 980000,
  parts: [
    { code: "receipts", effect: -224000, value: 10, before: 14 },
    { code: "average", effect: -336000, value: 42000, before: 70000 },
  ],
  kinds: [
    { code: "price", effect: 100000 },
    { code: "pieces", effect: -360000 },
    { code: "new", effect: 120000, value: 1 },
    { code: "gone", effect: -420000, value: 1 },
  ],
  goods: [row("Tea", 0, 420000), row("Juice", 120000, 0)],
  places: [{ role: "location", name: "Branch", rows: [row("Sergeli", 126000, 490000)] }],
  events: [
    { code: "constitution", text: null, first: "2026-12-08", last: "2026-12-08", about: false,
      days: 1, days_before: 0, inside: null, outside: null },
    { code: "note", ...NOTE, about: false, days: 5, days_before: 0, inside: 40000, outside: 90000 },
  ],
  closed: 2,
  closed_before: 0,
};

function show(language: Language = "en", notes: DayNote[] = [NOTE], explained: DashboardWhy | null = why) {
  const [messages, sample] = LANGUAGES[language];
  const desk = { ...structuredClone(sample["7"]), comparable: true } as unknown as Dashboard;
  const sent: { url: string; body: Record<string, unknown> }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init: RequestInit) => {
    const body = JSON.parse(String(init.body));
    sent.push({ url, body });
    if (url.endsWith("day-notes")) return Response.json(body);
    return Response.json({ ...desk, why: explained, day_notes: notes });
  }));
  render(
    <NextIntlClientProvider locale={language} messages={messages} timeZone="Asia/Tashkent"
      onError={(problem) => { throw problem; }}>
      <Desk dataset={{ id: "a1", name: "Sales" }} first={desk} query={{ days: 7 }} mode="home" />
    </NextIntlClientProvider>,
  );
  const words = messages.desk.why;
  fireEvent.click(screen.getByRole("button", { name: new RegExp(`${words.ask_fell}|${words.ask_rose}|${words.ask_changed}`.replace(/\?/g, "\\?")) }));
  return { sent, words };
}
const page = () => document.body.textContent!.replace(/\u00a0|\u202f/g, " ");

describe("why a time sold less than the one before", () => {
  it.each(Object.keys(LANGUAGES) as Language[])("is told by its parts: %s", async (language) => {
    const { sent, words } = show(language);
    expect(await screen.findByRole("heading", { name: words.fell })).toBeTruthy();
    expect(sent[0].body).toMatchObject({ days: 7, why: true });
    expect(page()).toContain(`−560${language === "en" ? "," : " "}000`);
    for (const said of [words.average, words.price, words.isGone, words.isNew, words.honest, words.event_constitution])
      expect(page()).toContain(said);
    for (const name of ["Tea", "Juice", "Sergeli", "Repairs"]) expect(page()).toContain(name);
  });

  it("keeps what the owner knows of some days, and forgets it", async () => {
    const { sent, words } = show();
    await screen.findByText("Repairs");
    expect(page()).toContain("On those days 40,000 a day on average, on the others 90,000.");
    const form = screen.getByRole("button", { name: words.keep }).closest("form")!;
    fireEvent.submit(form);
    expect(screen.getByRole("alert").textContent).toBe(words.wrong);
    const [first, , text] = form.querySelectorAll("input");
    fireEvent.change(first, { target: { value: "2026-12-09" } });
    fireEvent.change(text, { target: { value: "Sale" } });
    fireEvent.submit(form);
    await waitFor(() =>
      expect(sent.find((one) => one.url.endsWith("day-notes"))?.body).toEqual({
        notes: [NOTE, { first: "2026-12-09", last: "2026-12-09", text: "Sale" }],
      }),
    );
    fireEvent.click(screen.getByRole("button", { name: "Delete: Repairs" }));
    await waitFor(() =>
      expect(sent.filter((one) => one.url.endsWith("day-notes")).at(-1)!.body.notes).not.toContainEqual(NOTE),
    );
  });

  it("says so when there is nothing before, and can be closed", async () => {
    const { words } = show("en", [], null);
    expect(await screen.findByText(words.nothingBefore)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: words.close }));
    expect(screen.queryByText(words.nothingBefore)).toBeNull();
  });
});
