"use client";

import { useTranslations } from "next-intl";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";

import { buttonClass, fieldClass } from "@/components/button";
import { Icon } from "@/components/icons";
import { Skeleton } from "@/components/states";
import { Fold } from "@/components/ui";
import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import { askDesk, type DeskQuery } from "@/lib/desk";
import type { Dashboard, DayNote, WhyEvent, WhyPart, WhyRow } from "@dataanalix/shared-types";

import { Pane } from "./marks";
import type { DeskWords } from "./words";

const ROLES = ["category", "location", "payment", "seller", "customer"];
const EVENTS = [
  "new_year", "women", "navruz", "memory", "independence", "teachers", "constitution",
  "ramadan", "eid", "sacrifice",
];

/** What to call the change: a fall is asked about in other words than a rise. */
export const wayOf = (value: number, before: number) =>
  Math.abs(value - before) < 0.01 * Math.abs(before) ? "changed" : value < before ? "fell" : "rose";

/**
 * Why this time sold more or less than the one before it. The parts are arithmetic and add up to
 * the change; the calendar and the owner's notes only stand beside it, and it is said so.
 */
export function Why({
  dataset,
  query,
  words,
  monthly,
  onClose,
}: {
  dataset: { id: string };
  query: DeskQuery;
  words: DeskWords;
  monthly: boolean;
  onClose: () => void;
}) {
  const { t } = words;
  const errors = useTranslations("errors");
  const asked = JSON.stringify({ ...query, remember: undefined, why: true });
  const [found, setFound] = useState<{ asked: string; desk: Dashboard } | null>(null);
  const [problem, setProblem] = useState<ErrorKey | null>(null);
  const [notes, setNotes] = useState<DayNote[] | null>(null);
  const [round, setRound] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    let again: ReturnType<typeof setTimeout> | undefined;
    let left = 120;
    const ask = async () => {
      const result = await askDesk(dataset.id, JSON.parse(asked), stop.signal);
      if (stop.signal.aborted) return;
      if ("problem" in result) return setProblem(result.problem);
      if (result.desk.status !== "failed" && !(result.desk.status === "ready" && result.desk.complete) && left-- > 0) {
        again = setTimeout(ask, 300);
        return;
      }
      setProblem(null);
      setFound({ asked, desk: result.desk });
      setNotes(result.desk.day_notes ?? []);
    };
    void ask();
    return () => {
      stop.abort();
      clearTimeout(again);
    };
  }, [asked, dataset.id, round]);

  async function keep(next: DayNote[]) {
    try {
      const response = await fetch(`/api/datasets/${dataset.id}/day-notes`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ notes: next }),
      });
      const answer = await response.json().catch(() => null);
      if (!response.ok) return setProblem(apiErrorKey(String(answer?.error?.code ?? "")));
      setNotes(answer.notes);
      setRound((n) => n + 1); // with what a day sold in those days
    } catch {
      setProblem("unavailable");
    }
  }

  const close = (
    <button type="button" className={buttonClass("ghost", "!px-3")} onClick={onClose} aria-label={t("why.close")}>
      <Icon name="close" className="size-5" />
    </button>
  );
  const why = found?.asked === asked ? found.desk.why : undefined;
  if (why === undefined || problem) {
    return (
      <Pane title={t("why.changed")} tools={close}>
        {problem ? (
          <p role="alert" className="text-muted">
            {errors(problem)}
          </p>
        ) : (
          <div aria-busy="true">
            <p role="status" className="mb-3 text-muted">
              {t("loading")}
            </p>
            <Skeleton className="h-40" />
          </div>
        )}
      </Pane>
    );
  }
  if (why === null) {
    return (
      <Pane title={t("why.changed")} tools={close}>
        <p className="text-muted">{t("why.nothingBefore")}</p>
      </Pane>
    );
  }

  const change = why.value - why.before;
  const part = ({ code, value, before }: WhyPart) => {
    const count = value ?? 0;
    if (code === "average")
      return { label: t("why.average"), note: t("wasNow", { before: words.number(before ?? 0), now: words.number(count) }) };
    if (code === "receipts" || code === "rows")
      return { label: t(`why.${code}`), note: t("wasNow", { before: words.number(before ?? 0), now: words.number(count) }) };
    if (code === "new" || code === "gone") return { label: t(`why.${code}`, { count }), note: null };
    return { label: t(`why.${code}`), note: null };
  };
  const line = (row: WhyRow) => ({
    label: words.name(row.label),
    note: row.is_new
      ? t("why.isNew")
      : row.is_gone
        ? t("why.isGone")
        : t("wasNow", { before: words.number(row.before), now: words.number(row.value) }),
    effect: row.effect,
  });
  const lists = [
    { title: t("why.parts"), rows: why.parts.map((one) => ({ ...part(one), effect: one.effect })) },
    { title: t("why.kinds"), rows: why.kinds.map((one) => ({ ...part(one), effect: one.effect })) },
    { title: t("panel_product"), named: t("why.goods"), rows: why.goods.map(line) },
    ...why.places.map((place) => ({
      title: ROLES.includes(place.role) ? t(`panel_${place.role}` as "panel_product") : place.name,
      rows: place.rows.map(line),
    })),
  ].filter((list) => list.rows.length > 0);

  return (
    <Pane
      title={t(`why.${wayOf(why.value, why.before)}`)}
      note={t("why.times", { late: words.range(why.late, monthly), early: words.range(why.early, monthly) })}
      tools={close}
    >
      <p className="text-lg">
        <strong className={`figure ${change < 0 ? "text-bad" : "text-good"}`}>{signed(change, words)}</strong>{" "}
        <span className="text-muted">
          {t("wasNow", { before: words.number(why.before), now: words.number(why.value) })}
        </span>
      </p>
      <div className="grid gap-x-8 gap-y-6 md:grid-cols-2">
        {lists.map((list) => (
          <section key={list.title} className="min-w-0">
            <h3 className="mb-1 font-semibold">{list.named ?? list.title}</h3>
            <Effects rows={list.rows} words={words} />
          </section>
        ))}
      </div>
      <Beside
        why={why}
        notes={notes ?? []}
        words={words}
        monthly={monthly}
        span={found!.desk.span ?? null}
        onKeep={keep}
      />
      <p className="flex gap-2 text-sm text-muted">
        <Icon name="shield" className="size-5 text-brand-600" />
        <span>{t("why.honest")}</span>
      </p>
    </Pane>
  );
}

const signed = (value: number, words: DeskWords) =>
  `${value < 0 ? "−" : "+"}${words.number(Math.abs(value))}`;

function Effects({
  rows,
  words,
}: {
  rows: { label: string; note: string | null; effect: number }[];
  words: DeskWords;
}) {
  const most = Math.max(...rows.map((row) => Math.abs(row.effect)), 1e-9);
  return (
    <ul className="flex flex-col gap-2.5">
      {rows.map((row, n) => (
        <li key={`${n}-${row.label}`}>
          <span className="flex items-baseline justify-between gap-3">
            <span className="min-w-0 break-words">{row.label}</span>
            <span className={`figure shrink-0 font-semibold ${row.effect < 0 ? "text-bad" : "text-good"}`}>
              {signed(row.effect, words)}
            </span>
          </span>
          <span className="mt-1 block h-1.5 overflow-hidden rounded-full bg-mark-soft" aria-hidden="true">
            <span
              className={`block h-full rounded-full ${row.effect < 0 ? "bg-bad" : "bg-good"}`}
              style={{ width: `${Math.max((Math.abs(row.effect) / most) * 100, 1)}%` }}
            />
          </span>
          {row.note && <span className="block text-sm text-muted">{row.note}</span>}
        </li>
      ))}
    </ul>
  );
}

/** What no file tells: the calendar, days without a sale, and what the owner knows. */
function Beside({
  why,
  notes,
  words,
  monthly,
  span,
  onKeep,
}: {
  why: NonNullable<Dashboard["why"]>;
  notes: DayNote[];
  words: DeskWords;
  monthly: boolean;
  span: { first: string; last: string } | null;
  onKeep: (notes: DayNote[]) => Promise<void>;
}) {
  const { t } = words;
  const [wrong, setWrong] = useState(false);
  const known = why.events.filter((event) => EVENTS.includes(event.code));
  const eventOf = (note: DayNote) =>
    why.events.find((e) => e.code === "note" && e.first === note.first && e.last === note.last && e.text === note.text);
  const days = (event: WhyEvent | undefined) =>
    event?.inside != null && event.outside != null
      ? t("why.dayThen", { inside: words.number(event.inside), outside: words.number(event.outside) })
      : null;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const [first, text] = [String(data.get("first") ?? ""), String(data.get("text") ?? "").trim()];
    const last = String(data.get("last") ?? "") || first;
    const bad = !first || !text || first > last;
    setWrong(bad);
    if (bad) return;
    await onKeep([...notes, { first, last, text }]);
    form.reset();
  }

  const item = (key: string, title: string, time: string, note: string | null, action?: ReactNode) => (
    <li key={key} className="flex items-start gap-3">
      <Icon name="calendar" className="mt-0.5 size-5 text-brand-600" />
      <span className="min-w-0 flex-1">
        <span className="font-medium break-words">{title}</span>{" "}
        <span className="text-sm text-muted">{time}</span>
        {note && <span className="block text-sm text-muted">{note}</span>}
      </span>
      {action}
    </li>
  );
  const shut = why.closed !== why.closed_before;
  return (
    <section className="flex flex-col gap-3 border-t border-line pt-5">
      <h3 className="font-semibold">{t("why.beside")}</h3>
      {(known.length > 0 || notes.length > 0 || shut) && (
        <ul className="flex flex-col gap-3">
          {shut &&
            item("closed", t("why.closed", { now: why.closed, before: why.closed_before }), "", null)}
          {known.map((event) =>
            item(
              `${event.code}-${event.first}`,
              t(`why.event_${event.code}` as "why.event_eid"),
              `${words.range(event)}${event.about ? ` ${t("why.about")}` : ""}`,
              days(event),
            ),
          )}
          {notes.map((note, n) =>
            item(
              `note-${n}`,
              note.text,
              words.range(note),
              days(eventOf(note)),
              <button
                type="button"
                className="flex size-9 shrink-0 items-center justify-center rounded-full text-muted hover:bg-canvas hover:text-ink"
                aria-label={t("why.forget", { text: note.text })}
                onClick={() => void onKeep(notes.filter((_, at) => at !== n))}
              >
                <Icon name="trash" className="size-5" />
              </button>,
            ),
          )}
        </ul>
      )}
      {!monthly && (
        <Fold label={t("why.write")} open={notes.length === 0}>
          <p className="mb-3 text-sm text-muted">{t("why.writeHint")}</p>
          <form onSubmit={submit} className="flex flex-wrap items-end gap-3" noValidate>
            {(["first", "last"] as const).map((name) => (
              <label key={name} className="flex flex-col gap-1.5 text-sm font-medium">
                {t(name === "first" ? "from" : "to")}
                <input
                  type="date"
                  name={name}
                  min={span?.first}
                  max={span?.last}
                  className={`${fieldClass} !w-auto`}
                />
              </label>
            ))}
            <label className="flex min-w-0 flex-1 basis-56 flex-col gap-1.5 text-sm font-medium">
              {t("why.what")}
              <input name="text" maxLength={200} placeholder={t("why.whatExample")} className={fieldClass} />
            </label>
            <button className={buttonClass("secondary")}>{t("why.keep")}</button>
          </form>
          {wrong && (
            <p role="alert" className="mt-2 text-sm text-red-700">
              {t("why.wrong")}
            </p>
          )}
        </Fold>
      )}
    </section>
  );
}
