import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { AnalystAsk } from "@/components/analyst-ask";
import { NamePicker } from "@/components/name-picker";
import { ReportForm } from "@/components/report-form";
import type { AnalystNameChoice, SalesColumnsGuess } from "@dataanalix/shared-types";

import en from "../messages/en.json";

/**
 * A form that failed keeps what was filled in. The browser's own values are reset after each
 * attempt, so these are the real forms with their real server actions, and an API that refuses.
 */
const calls = vi.hoisted(() => ({ api: vi.fn() }));
vi.mock("@/lib/api", () => calls);
vi.mock("@/lib/auth/session", () => ({ requireUser: vi.fn() }));
vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));
vi.mock("next/navigation", () => ({ redirect: vi.fn(), useRouter: () => ({}) }));

const [OCTOBER, NOVEMBER, CONVERSATION, MESSAGE] = [1, 2, 3, 4].map(
  (n) => `00000000-0000-4000-8000-00000000000${n}`,
);

beforeEach(() => calls.api.mockResolvedValue({ ok: false, code: "analyst_not_ready" }));
afterEach(() => {
  cleanup();
  calls.api.mockReset();
});

const show = (form: ReactNode) =>
  render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="Asia/Tashkent">
      {form}
    </NextIntlClientProvider>,
  );

/** Presses a button and waits for the answer; what was sent to the API. */
async function send(button: string) {
  const attempt = calls.api.mock.calls.length + 1;
  fireEvent.click(screen.getByRole("button", { name: button }));
  await waitFor(() => expect(calls.api).toHaveBeenCalledTimes(attempt));
  await waitFor(() => expect(screen.getByRole("alert").textContent).toBeTruthy());
  return calls.api.mock.calls[attempt - 1][1].body;
}

it("keeps the file, the question and the tick of a question", async () => {
  show(
    <AnalystAsk
      datasets={[
        { id: OCTOBER, label: "Oktabr" },
        { id: NOVEMBER, label: "Noyabr" },
      ]}
      selected=""
      examples={[]}
    />,
  );
  const file = () => screen.getByLabelText<HTMLSelectElement>(en.analyst.dataset);
  const question = () => screen.getByLabelText<HTMLTextAreaElement>(en.analyst.question);
  const review = () => screen.getByRole<HTMLInputElement>("checkbox");
  expect(file().value).toBe("");

  fireEvent.change(file(), { target: { value: NOVEMBER } });
  fireEvent.change(question(), { target: { value: "Qaysi mahsulot ko'p?" } });
  fireEvent.click(review());
  const asked = { dataset_id: NOVEMBER, question: "Qaysi mahsulot ko'p?", review: true };
  expect(await send(en.analyst.send)).toEqual(asked);
  expect(screen.getByRole("alert").textContent).toContain(en.errors.analystNotReady);
  expect([file().value, question().value, review().checked]).toEqual([
    NOVEMBER, asked.question, true,
  ]);
  // Nothing is lost after a second failure either, and a change between two tries is followed.
  expect(await send(en.analyst.retry)).toEqual(asked);
  fireEvent.change(file(), { target: { value: OCTOBER } });
  fireEvent.click(review());
  expect(await send(en.analyst.retry)).toEqual({ ...asked, dataset_id: OCTOBER, review: false });
  expect([file().value, question().value, review().checked]).toEqual([
    OCTOBER, asked.question, false,
  ]);
});

it("asks in the same conversation without a choice of files", async () => {
  show(<AnalystAsk conversationId={CONVERSATION} />);
  expect(screen.queryByRole("combobox")).toBeNull();
  const question = () => screen.getByLabelText<HTMLTextAreaElement>(en.analyst.question);
  fireEvent.change(question(), { target: { value: "Noyabrda-chi?" } });
  expect(await send(en.analyst.send)).toEqual({ question: "Noyabrda-chi?", review: false });
  expect(calls.api.mock.calls[0][0]).toBe(`/conversations/${CONVERSATION}/messages`);
  expect(question().value).toBe("Noyabrda-chi?");
});

it("keeps the language and the AI summary of a report", async () => {
  const guess = {
    status: "ready", sheet: 0, sheets: [], columns: [], detected: {}, amount_is_price: false,
    unsure: [], notes: [],
  } satisfies SalesColumnsGuess;
  show(
    <ReportForm
      datasetId={OCTOBER}
      guess={guess}
      sheetChosen={false}
      defaultLanguage="en"
      asked={{}}
    />,
  );
  fireEvent.change(screen.getByLabelText(en.reports.language), { target: { value: "uz" } });
  fireEvent.click(screen.getByRole("checkbox", { name: new RegExp(en.reports.includeAi) }));
  const asked = { language: "uz", include_ai: true };
  expect(await send(en.reports.make)).toMatchObject(asked);
  expect(await send(en.reports.make)).toMatchObject(asked);
});

it("keeps what was picked for names that are not in the table", async () => {
  const choice = (written: string): AnalystNameChoice => ({
    column: "Mahsulot", written, more: 0,
    options: ["Choy", "Kofe"].map((label) => ({ label, count: 1, every: false })),
  });
  show(
    <NamePicker
      conversationId={CONVERSATION}
      messageId={MESSAGE}
      choices={[choice("чойнак"), choice("кофейник")]}
    />,
  );
  const [, second, third] = screen.getAllByRole("radio");
  fireEvent.click(second);
  fireEvent.click(third);
  expect(await send(en.analyst.calculate)).toEqual({ picks: [1, 0] });
  expect(await send(en.analyst.calculate)).toEqual({ picks: [1, 0] });
});
