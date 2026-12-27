"use client";

import Link from "next/link";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";

import { buttonClass, fieldClass } from "@/components/button";
import { Icon } from "@/components/icons";
import { Skeleton } from "@/components/states";
import { TwoColumns } from "@/components/two-columns";
import { Fold } from "@/components/ui";
import type { ErrorKey } from "@/lib/api-errors";
import {
  addressOf,
  askDesk,
  findings,
  inMonths,
  lengthOf,
  panelOf,
  PERIODS,
  questions,
  ROLES,
  type DeskQuery,
  type Role,
} from "@/lib/desk";
import { query as addressQuery } from "@/lib/list-query";
import type { Dashboard, DashboardCard, DashboardPanel, DashboardRoles } from "@dataanalix/shared-types";

import { Change, Pane, RowsTable } from "./marks";
import { ListPane, Segments } from "./panels";
import { ShareButton } from "./share-button";
import { OnDesk } from "./sheet";
import { Trend } from "./trend";
import { wayOf, Why } from "./why";
import { useDeskWords, type DeskWords } from "./words";

type Props = {
  dataset: { id: string; name: string };
  /** The answer that came with the page, so that something is there to read at once. */
  first: Dashboard | null;
  problem?: ErrorKey | null;
  query: DeskQuery;
  /** "home" shows only what an owner looks at every day; "full" shows everything. */
  mode: "home" | "full";
  /** Shown beside the findings on the home page. */
  aside?: ReactNode;
  /** Ready answers by the number of days ("all" for everything): the sample on the first page. */
  canned?: Record<string, Dashboard>;
};

const ready = (desk: Dashboard | null) => desk?.status === "ready" && desk.complete;
const HOME_FIGURES = ["profit", "receipts", "average", "rows", "day", "quantity", "mean"];

/**
 * What a file says, at a glance: how much, better or worse, and what to do about it. All numbers
 * come from the server, where each was calculated and then checked a second way.
 */
export function Desk({ dataset, first, problem: refused = null, query: given, mode, aside, canned }: Props) {
  const words = useDeskWords();
  const { t } = words;
  const errors = useTranslations("errors");
  const [asking, setAsking] = useState(given);
  // A choice is kept once, when it is made: what is asked after it only looks.
  const query: DeskQuery = { ...asking, remember: undefined };
  const [desk, setDesk] = useState(first);
  const [problem, setProblem] = useState<ErrorKey | null>(refused);
  const [busy, setBusy] = useState(!ready(first) && !refused && first?.status !== "failed");
  const [explained, setExplained] = useState(false);
  const answered = useRef(!busy);

  useEffect(() => {
    if (answered.current || canned) {
      answered.current = false; // from now on every change has to be asked
      return;
    }
    const stop = new AbortController();
    let again: ReturnType<typeof setTimeout> | undefined;
    let left = 120;
    const ask = async () => {
      const found = await askDesk(dataset.id, asking, stop.signal);
      if (stop.signal.aborted) return;
      if ("problem" in found) {
        setProblem(found.problem);
        setBusy(false);
        return;
      }
      setProblem(null);
      setDesk(found.desk);
      // A file is read once; the figures of a large one arrive a part at a time.
      if (found.desk.status !== "failed" && !ready(found.desk) && left-- > 0) {
        again = setTimeout(ask, found.desk.status === "preparing" ? 1500 : 150);
      } else setBusy(false);
    };
    void ask();
    return () => {
      stop.abort();
      clearTimeout(again);
    };
  }, [asking, dataset.id, canned]);

  function change(next: DeskQuery) {
    if (canned) {
      setDesk(canned[String(next.days ?? "all")] ?? desk);
      setAsking(next);
      return;
    }
    setAsking(next);
    setProblem(null);
    setBusy(true);
    const { pathname, search } = window.location;
    const kept = Object.fromEntries(new URLSearchParams(search));
    for (const key of ["days", "from", "to"]) delete kept[key];
    window.history.replaceState(null, "", pathname + addressQuery({ ...kept, ...addressOf(next) }));
  }

  const pick = (column: number | null | undefined, value: string | null) => {
    if (column == null || canned) return;
    const others = (query.filters ?? []).filter((filter) => filter.column !== column);
    change({ ...query, filters: [...others, { column, value }] });
  };

  if (problem) {
    return (
      <Pane title={errors("generic")}>
        <p role="alert" className="text-muted">
          {errors(problem)}
        </p>
        <div>
          <button type="button" className={buttonClass("secondary")} onClick={() => change({ ...query })}>
            {t("columnsApply")}
          </button>
        </div>
      </Pane>
    );
  }
  if (!desk || desk.status === "preparing") {
    return <DeskSkeleton note={desk ? t("preparing") : t("loading")} />;
  }
  if (desk.status === "failed") {
    const why =
      desk.error_code === "dashboard_empty"
        ? "failedEmpty"
        : desk.error_code === "dashboard_bad_columns"
          ? "failedColumns"
          : "failedReading";
    return (
      <Pane title={dataset.name}>
        <p role="alert" className="text-muted">
          {t(why)}
        </p>
        {why === "failedColumns" && (
          <div>
            <button
              type="button"
              className={buttonClass("secondary")}
              onClick={() => change({ ...query, columns: undefined, filters: [] })}
            >
              {t("columnsApply")}
            </button>
          </div>
        )}
      </Pane>
    );
  }

  const full = mode === "full";
  const told = findings(desk, full ? 20 : 4);
  const filters = query.filters ?? [];
  const columnName = (at: number) => desk.columns.find((c) => c.index === at)?.name ?? "";
  const lists = desk.panels.filter((panel) => panel.kind !== "line");
  const homeLists = (["product", "weekdays"] as const)
    .map((id) => panelOf(desk, id))
    .concat(lists)
    .filter((panel, n, all): panel is DashboardPanel => !!panel && all.indexOf(panel) === n)
    .slice(0, 2);
  const shownLists = full ? lists : homeLists;
  const pane = (panel: DashboardPanel) => (
    <ListPane
      panel={panel}
      words={words}
      measure={desk.measure}
      monthly={desk.monthly}
      most={full ? undefined : 6}
      tables={full}
      onPick={panel.column != null && !canned ? (label) => pick(panel.column, label) : undefined}
    />
  );
  const main = desk.cards[0];
  const ask =
    desk.comparable && !canned && !explained ? (
      <button type="button" className={buttonClass("secondary")} onClick={() => setExplained(true)}>
        <Icon name="help" className="size-5" />
        {t(`why.ask_${main?.before == null ? "changed" : wayOf(main.value, main.before)}`)}
      </button>
    ) : null;
  const why = explained && !canned && (
    <Why
      dataset={dataset}
      query={query}
      words={words}
      monthly={desk.monthly}
      onClose={() => setExplained(false)}
    />
  );
  const waiting = busy ? "opacity-60 transition-opacity delay-150" : "transition-opacity";

  return (
    <div className="flex min-w-0 flex-col gap-4 sm:gap-5">
      <div className="flex flex-wrap items-center gap-2">
        <Periods desk={desk} query={query} onChange={change} words={words} dates={full} />
        {filters.map((filter) => (
          <button
            key={filter.column}
            type="button"
            title={columnName(filter.column)}
            onClick={() => change({ ...query, filters: filters.filter((f) => f !== filter) })}
            className="inline-flex min-h-11 max-w-full items-center gap-2 rounded-full bg-brand-600 px-4 text-sm font-semibold text-white"
          >
            <span className="truncate">{t("only", { value: words.name(filter.value) })}</span>
            <Icon name="close" className="size-4" />
          </button>
        ))}
        {filters.length > 0 && (
          <button
            type="button"
            className={buttonClass("ghost")}
            onClick={() => change({ ...query, filters: [] })}
          >
            {t("clear")}
          </button>
        )}
        <span role="status" className="text-sm text-muted">
          {busy ? t("loading") : ""}
        </span>
      </div>

      {full ? (
        <div className={`flex min-w-0 flex-col gap-4 sm:gap-5 ${waiting}`} aria-busy={busy}>
          <Hero desk={desk} words={words} ask={ask} full />
          {why}
          {told.length > 0 && <Attention told={told} words={words} wide />}
        </div>
      ) : (
        <div className={`grid min-w-0 gap-4 sm:gap-5 lg:grid-cols-3 ${waiting}`} aria-busy={busy}>
          <Hero desk={desk} words={words} ask={ask} className="lg:col-span-2" />
          <div className="flex min-w-0 flex-col gap-4 sm:gap-5">
            <Attention told={told} words={words} />
            <OnDesk value={{ sheet: desk.sheet ?? null, questions: questions(desk) }}>{aside}</OnDesk>
          </div>
        </div>
      )}

      {!full && why}

      {shownLists.length > 0 && (
        <div className={waiting}>
          <TwoColumns
            fill={!full}
            items={shownLists.map((panel) => ({ key: panel.id, tall: tall(panel), node: pane(panel) }))}
          />
        </div>
      )}

      {!canned && !full && (
        <div className="flex flex-wrap gap-2">
          <Link
            href={`/datasets/${dataset.id}/reports/new${addressQuery(desk.window && Object.keys(addressOf(query)).length > 0 ? { from: desk.window.first, to: desk.window.last } : {})}`}
            className={buttonClass("primary")}
          >
            <Icon name="report" className="size-5" />
            {t("report")}
          </Link>
          <Link
            href={`/datasets/${dataset.id}${addressQuery(addressOf(query))}`}
            className={buttonClass("secondary")}
          >
            <Icon name="chart" className="size-5" />
            {t("allCharts")}
          </Link>
          <ShareButton desk={desk} name={dataset.name} words={words} />
        </div>
      )}

      {!canned && (full || desk.unsure.length > 0) && (
        <Columns key={desk.sheet} desk={desk} query={query} onChange={change} words={words} />
      )}
      {full && panelOf(desk, "trend") === undefined && desk.span === null && (
        <p className="px-1 text-sm text-muted">{t("noDate")}</p>
      )}
      <Checked desk={desk} words={words} hint={full && lists.some((l) => l.kind === "bars")} />
    </div>
  );
}

/** About how tall a pane is, in lines of a list. */
const tall = (panel: DashboardPanel) =>
  4 +
  (panel.kind === "weekdays"
    ? 5
    : panel.kind === "movers"
      ? Math.min(Math.max(panel.up?.length ?? 0, panel.down?.length ?? 0), 5) * 1.2
      : (panel.rows?.length ?? 0));

function Periods({
  desk,
  query,
  onChange,
  words,
  dates,
}: {
  desk: Dashboard;
  query: DeskQuery;
  onChange: (query: DeskQuery) => void;
  words: DeskWords;
  dates: boolean;
}) {
  const { t } = words;
  const [open, setOpen] = useState(false);
  const length = lengthOf(desk.span);
  if (!desk.span || length < 2) return null;
  const options = [
    ...PERIODS.filter((days) => days < length && (days > 7 || !desk.monthly)).map((days) => ({
      value: String(days),
      label: desk.monthly ? t("inMonths", { count: inMonths(days) }) : t("days", { count: days }),
    })),
    { value: "all", label: t("all") },
    ...(dates ? [{ value: "dates", label: t("dates") }] : []),
  ];
  if (options.length < 2) return null;
  const own = !!(query.first || query.last);
  const known = query.days && options.some((o) => o.value === String(query.days));
  const now = open || own ? "dates" : known ? String(query.days) : query.days && query.days < length ? "" : "all";

  function choose(value: string) {
    if (value === "dates") return setOpen(true);
    setOpen(false);
    onChange({
      ...query,
      first: undefined,
      last: undefined,
      days: value === "all" ? undefined : Number(value),
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const [a, b] = [String(form.get("first") ?? ""), String(form.get("last") ?? "")];
    if (!a && !b) return choose("all");
    const [first, last] = a && b && a > b ? [b, a] : [a, b];
    setOpen(false);
    onChange({ ...query, days: undefined, first: first || null, last: last || null });
  }

  return (
    <div className="flex max-w-full flex-wrap items-center gap-2">
      <Segments label={t("period")} options={options} value={now} onChange={choose} />
      {now === "dates" && (
        <form onSubmit={submit} className="flex flex-wrap items-center gap-2 text-sm">
          {(["first", "last"] as const).map((name) => (
            <label key={name} className="flex items-center gap-2 text-muted">
              {t(name === "first" ? "from" : "to")}
              <input
                type="date"
                name={name}
                min={desk.span!.first}
                max={desk.span!.last}
                defaultValue={(desk.window ?? desk.span!)[name]}
                className={`${fieldClass} !w-auto !text-sm`}
              />
            </label>
          ))}
          <button className={buttonClass("secondary")}>{t("apply")}</button>
        </form>
      )}
    </div>
  );
}

/** What the big figure is without. */
const LeftOut = ({ children }: { children: ReactNode }) => (
  <p className="mt-2 flex max-w-prose gap-2 text-sm text-muted">
    <Icon name="alert" className="mt-0.5 size-4 shrink-0" />
    <span className="min-w-0 break-words">{children}</span>
  </p>
);

const cardName = (card: DashboardCard, all: DashboardCard[], words: DeskWords) =>
  card.id === "mean"
    ? words.t("card_mean", { name: card.name ?? "" })
    : card.id === "average" && !all.some((c) => c.id === "receipts")
      ? words.t("card_averageRow")
      : words.t(`card_${card.id}` as "card_sales");

function Hero({
  desk,
  words,
  ask,
  full = false,
  className = "",
}: {
  desk: Dashboard;
  words: DeskWords;
  /** The button that explains the change. */
  ask?: ReactNode;
  full?: boolean;
  className?: string;
}) {
  const { t } = words;
  const reading = useTranslations("reading.note");
  const trend = panelOf(desk, "trend");
  const steps = Object.keys(trend?.series ?? {});
  const [step, setStep] = useState<string | null>(null);
  const [view, setView] = useState<"chart" | "table">("chart");
  const [main, ...rest] = desk.cards;
  if (!main) return null;
  const period = step && steps.includes(step) ? step : (trend?.period ?? "day");
  const points = trend?.series?.[period] ?? [];
  const length = lengthOf(desk.window);
  const months = desk.monthly ? "Months" : "";
  const count = desk.monthly ? inMonths(length) : length;
  /** Rows with a word where the price should be: the sum above is without them. */
  const left = desk.measure === "money" ? desk.notes.filter((n) => n.code === "not_number") : [];
  /** The same where the days stand side by side: a word under a day. */
  const skipped = desk.notes.find((n) => n.code === "skipped");
  const figures = full
    ? rest
    : [...rest].sort((a, b) => HOME_FIGURES.indexOf(a.id) - HOME_FIGURES.indexOf(b.id)).slice(0, 4);
  const change = main.percent;
  const compared =
    change == null
      ? null
      : Math.abs(change) < 1
        ? t(`equal${months}`, { count })
        : t(`${change > 0 ? "more" : "less"}${months}`, { count, percent: words.percent(change) });

  return (
    <section className={`glass flex min-w-0 flex-col gap-5 rounded-card p-5 sm:p-7 ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h2 className="flex flex-wrap items-baseline gap-x-2.5 text-lg font-semibold">
            {cardName(main, desk.cards, words)}
            {desk.window && (
              <span className="text-base font-normal text-muted">{words.range(desk.window, desk.monthly)}</span>
            )}
          </h2>
          <p className="figure text-[2.6rem] leading-tight font-bold break-words sm:text-6xl">
            {words.number(main.value)}
          </p>
          {compared && (
            <p className="mt-1 flex flex-wrap items-center gap-x-2">
              <span
                className={`inline-flex items-center gap-1 font-semibold ${
                  Math.abs(change!) < 1 ? "" : change! > 0 ? "text-good" : "text-bad"
                }`}
              >
                <Icon
                  name={Math.abs(change!) < 1 ? "same" : change! > 0 ? "up" : "down"}
                  className="size-5"
                />
                {compared}
              </span>
              <span className="text-muted">{t("wasBefore", { value: words.number(main.before ?? 0) })}</span>
            </p>
          )}
          {ask && <div className="mt-3">{ask}</div>}
          {left.map((note) => (
            <LeftOut key={note.column}>
              {t("leftOut", {
                count: note.count ?? 0,
                name: desk.columns.find((c) => c.index === note.column)?.name ?? "",
                written: note.written ?? "",
              })}
            </LeftOut>
          ))}
          {skipped && (
            <LeftOut>
              {reading("skipped", { count: skipped.count ?? 0, written: skipped.written ?? "" })}
            </LeftOut>
          )}
        </div>
        {full && steps.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {steps.length > 1 && (
              <Segments
                small
                label={t("steps")}
                value={period}
                onChange={setStep}
                options={steps.map((value) => ({ value, label: t(`by_${value}` as "by_day") }))}
              />
            )}
            <Segments
              small
              label={cardName(main, desk.cards, words)}
              value={view}
              onChange={setView}
              options={[
                { value: "chart", label: t("chart") },
                { value: "table", label: t("table") },
              ]}
            />
          </div>
        )}
      </div>

      {points.length > 1 &&
        (view === "chart" ? (
          <Trend points={points} period={period} words={words} />
        ) : (
          <RowsTable
            rows={points.map((p) => ({ label: words.point(p.label, period), value: p.value, rows: p.rows }))}
            words={words}
            measure={desk.measure}
            first={t("head_day")}
          />
        ))}

      {figures.length > 0 && (
        <dl className="grid grid-cols-2 gap-x-4 gap-y-4 border-t border-line pt-5 sm:grid-cols-4">
          {figures.map((card, n) => (
            <div key={`${card.id}-${n}`} className="min-w-0">
              <dt className="text-sm text-muted break-words">{cardName(card, desk.cards, words)}</dt>
              <dd>
                <span className="figure block text-xl font-semibold break-words">
                  {words.number(card.value)}
                </span>
                <span className="flex flex-wrap items-center gap-x-2 text-sm">
                  {card.percent != null && <Change percent={card.percent} words={words} />}
                  {card.share != null && (
                    <span className="text-muted">{t("margin", { percent: words.percent(card.share) })}</span>
                  )}
                  {!!card.missing && (
                    <span className="text-muted">{t("costUnknown", { count: card.missing })}</span>
                  )}
                </span>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </section>
  );
}

const SIGNS = { good: "up", bad: "alert", info: "lamp" } as const;

function Attention({
  told,
  words,
  wide = false,
}: {
  told: Dashboard["insights"];
  words: DeskWords;
  /** Beside each other over the whole page, not one under another beside the chart. */
  wide?: boolean;
}) {
  const { t } = words;
  return (
    <Pane title={t("attention")} className="grow">
      {told.length === 0 ? (
        <p className="text-muted">{t("nothingStands")}</p>
      ) : (
        <ul className={wide ? "grid gap-x-8 gap-y-4 sm:grid-cols-2 xl:grid-cols-3" : "flex flex-col gap-4"}>
          {told.map((insight, n) => {
            const { text, advice } = words.told(insight);
            const tone = {
              good: "bg-green-50 text-green-800",
              bad: "bg-red-50 text-red-800",
              info: "bg-brand-50 text-brand-700",
            }[insight.tone];
            return (
              <li key={`${insight.code}-${n}`} className="flex gap-3">
                <span className={`flex size-9 shrink-0 items-center justify-center rounded-full ${tone}`}>
                  <Icon
                    name={insight.code === "asleep" ? "moon" : insight.code === "weekday" ? "calendar" : SIGNS[insight.tone]}
                    className="size-5"
                  />
                </span>
                <span className="min-w-0">
                  <span className="block font-medium break-words">{text}</span>
                  {advice && <span className="block text-sm text-muted">{advice}</span>}
                </span>
              </li>
            );
          })}
        </ul>
      )}
    </Pane>
  );
}

const NUMBERS: Role[] = ["amount", "quantity", "cost", "profit"];

function Columns({
  desk,
  query,
  onChange,
  words,
}: {
  desk: Dashboard;
  query: DeskQuery;
  onChange: (query: DeskQuery) => void;
  words: DeskWords;
}) {
  const { t } = words;
  const [more, setMore] = useState(false);
  const roles = (desk.roles ?? {}) as DashboardRoles;
  const named = (some: string[]) => some.map((role) => t(`role_${role}` as "role_date")).join(", ");
  // Asked first is only what the site is not sure of.
  const doubtful = ROLES.filter((role) => desk.unsure.includes(role));
  const shown = more || doubtful.length === 0 ? ROLES : doubtful;
  const fits = (role: Role) => (column: Dashboard["columns"][number]) =>
    NUMBERS.includes(role)
      ? ["integer", "decimal", "number"].includes(column.type)
      : role !== "date" || ["date", "datetime"].includes(column.type);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const columns: Partial<Record<Role, number | null>> = {};
    for (const role of ROLES) {
      const now = roles[role] ?? null;
      const value = form.get(role);
      const picked = value === null ? now : value === "" ? null : Number(value);
      // What nobody corrected or confirmed is left to the site.
      const said = picked !== now || desk.unsure.includes(role) || desk.chosen.includes(role);
      if (said) columns[role] = picked;
    }
    // Values that were clicked on may be of a column that is no longer looked at.
    onChange({ ...query, sheet: desk.sheet, columns, remember: true, filters: [] });
  }

  return (
    <section className="glass rounded-card px-5 py-3 sm:px-6">
      <Fold
        open={desk.unsure.length > 0}
        label={<span className="text-base font-semibold text-ink">{t("columnsTitle")}</span>}
      >
        <p className="mb-4 text-sm text-muted">
          {desk.unsure.length > 0
            ? t("columnsUnsure", { names: named(desk.unsure) })
            : desk.chosen.length > 0
              ? t("columnsChosen", { names: named(desk.chosen) })
              : t("columnsBody")}
        </p>
        <form onSubmit={submit} className="flex flex-col gap-4 pb-3">
          {desk.sheets.length > 1 && (
            <label className="flex max-w-xs flex-col gap-1.5 text-sm font-medium">
              {t("sheet")}
              <select
                defaultValue={desk.sheet ?? 0}
                className={fieldClass}
                onChange={(event) =>
                  onChange({ sheet: Number(event.target.value), days: query.days, remember: true })
                }
              >
                {desk.sheets.map((sheet) => (
                  <option key={sheet.index} value={sheet.index}>
                    {sheet.name}
                  </option>
                ))}
              </select>
            </label>
          )}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {shown.map((role) => (
              <label key={role} className="flex min-w-0 flex-col gap-1.5 text-sm font-medium">
                {t(`role_${role}`)}
                <select
                  key={String(roles[role] ?? "")}
                  name={role}
                  defaultValue={roles[role] ?? ""}
                  className={fieldClass}
                >
                  <option value="">{t("columnNone")}</option>
                  {desk.columns.filter(fits(role)).map((column) => (
                    <option key={column.index} value={column.index}>
                      {column.name}
                    </option>
                  ))}
                </select>
              </label>
            ))}
          </div>
          <div className="flex flex-wrap gap-2">
            <button className={buttonClass("primary")}>{t("columnsApply")}</button>
            {shown !== ROLES && (
              <button type="button" className={buttonClass("ghost")} onClick={() => setMore(true)}>
                {t("columnsMore")}
              </button>
            )}
            {desk.chosen.length > 0 && (
              <button
                type="button"
                className={buttonClass("ghost")}
                onClick={() =>
                  onChange({
                    ...query,
                    sheet: undefined,
                    columns: undefined,
                    remember: false,
                    filters: [],
                  })
                }
              >
                {t("columnsForget")}
              </button>
            )}
          </div>
        </form>
      </Fold>
    </section>
  );
}

function Checked({ desk, words, hint }: { desk: Dashboard; words: DeskWords; hint: boolean }) {
  const { t } = words;
  const checks = desk.checks;
  const count = checks ? checks.verified + checks.unverified + checks.failed : 0;
  if (!checks || count === 0) return null;
  return (
    <p className="flex items-start gap-2 px-1 text-sm text-muted">
      <Icon name="shield" className="size-5 text-brand-600" />
      <span>
        {checks.verified === count
          ? t("checked")
          : t("checkedPart", { verified: checks.verified, count })}
        {hint && ` ${t("tapHint")}`}
      </span>
    </p>
  );
}

/** The shape of the desk while it is being counted. */
export function DeskSkeleton({ note }: { note?: string }) {
  return (
    <div className="flex flex-col gap-4 sm:gap-5" aria-busy="true">
      {note && (
        <p role="status" className="px-1 text-muted">
          {note}
        </p>
      )}
      <div className="grid gap-4 sm:gap-5 lg:grid-cols-3">
        <Skeleton className="h-96 !rounded-card lg:col-span-2" />
        <Skeleton className="h-96 !rounded-card" />
      </div>
      <div className="grid gap-4 sm:gap-5 lg:grid-cols-2">
        <Skeleton className="h-72 !rounded-card" />
        <Skeleton className="h-72 !rounded-card" />
      </div>
    </div>
  );
}
