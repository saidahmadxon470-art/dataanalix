"use client";

import { useRouter } from "next/navigation";
import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import { visibleWindow } from "@/lib/table-window";
import type { Preview } from "@dataanalix/shared-types";

import { buttonClass } from "./button";
import { Card } from "./card";
import { Icon } from "./icons";
import { ReadingNotes } from "./reading-notes";
import { Skeleton } from "./states";

export const PAGE_SIZES = [25, 50, 100, 200];
const ROW_HEIGHT = 36;
const NUMBER_WIDTH = 72;
const WIDTH = 180;
const MIN_WIDTH = 80;
const MAX_WIDTH = 640;
const POLL_MS = 1500;

type Query = {
  page: number;
  limit: number;
  search: string;
  sort: number | null;
  order: "asc" | "desc";
  sheet: number;
};

type State = {
  phase: "loading" | "preparing" | "ready" | "failed";
  data?: Preview;
  error?: ErrorKey | "unreadable";
};

const control =
  "min-h-10 rounded-lg border border-field bg-surface px-3 py-2 text-sm font-normal text-ink";

function address(datasetId: string, query: Query) {
  const params = new URLSearchParams({
    page: String(query.page),
    limit: String(query.limit),
    sheet: String(query.sheet),
  });
  if (query.search) params.set("search", query.search);
  if (query.sort !== null) {
    params.set("sort", String(query.sort));
    params.set("order", query.order);
  }
  return `/api/datasets/${datasetId}/preview?${params}`;
}

export function DataViewer({ datasetId, counted }: { datasetId: string; counted: boolean }) {
  const t = useTranslations("preview");
  const reading = useTranslations("reading");
  const errors = useTranslations("errors");
  const format = useFormatter();
  const router = useRouter();
  const [query, setQuery] = useState<Query>({
    page: 1,
    limit: 50,
    search: "",
    sort: null,
    order: "asc",
    sheet: 0,
  });
  const [term, setTerm] = useState("");
  const [state, setState] = useState<State>({ phase: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [widths, setWidths] = useState<Record<number, number>>({});
  const [scroll, setScroll] = useState({ top: 0, left: 0 });
  const [size, setSize] = useState({ width: 1024, height: 480 });
  const box = useRef<HTMLDivElement>(null);
  const refreshed = useRef(counted);

  /** Keeps the current rows on screen, marked as out of date, while new ones are fetched. */
  const reload = () => setState((current) => ({ phase: "loading", data: current.data }));

  const change = (next: Partial<Query>) => {
    reload();
    setQuery((current) => ({ ...current, page: 1, ...next }));
    box.current?.scrollTo?.({ top: 0 });
  };

  // Wait for a pause in typing before searching.
  useEffect(() => {
    if (term === query.search) return;
    const timer = setTimeout(() => {
      setState((current) => ({ phase: "loading", data: current.data }));
      setQuery((current) => ({ ...current, page: 1, search: term }));
      box.current?.scrollTo?.({ top: 0 });
    }, 400);
    return () => clearTimeout(timer);
  }, [term, query.search]);

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const fail = (error: State["error"]) =>
      setState((current) => ({ phase: "failed", data: current.data, error }));

    async function load() {
      try {
        const response = await fetch(address(datasetId, query), { signal: stop.signal });
        const body = await response.json();
        if (!response.ok) return fail(apiErrorKey(String(body?.error?.code ?? "")));
        if (body.status === "preparing") {
          setState((current) => ({ phase: "preparing", data: current.data }));
          timer = setTimeout(load, POLL_MS);
        } else if (body.status === "failed") {
          const code = String(body.error_code);
          if (code === "unavailable") fail("unavailable");
          else fail(code === "failed" ? "unreadable" : apiErrorKey(code));
        } else {
          setState({ phase: "ready", data: body });
          if (!refreshed.current) {
            refreshed.current = true;
            router.refresh(); // the file has now been counted: show it in the details
          }
        }
      } catch {
        if (!stop.signal.aborted) fail("unavailable");
      }
    }

    load();
    return () => {
      stop.abort();
      clearTimeout(timer);
    };
  }, [datasetId, query, attempt, router]);

  const ready = state.data !== undefined;
  useEffect(() => {
    const element = box.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(() => {
      if (element.clientWidth) {
        setSize({ width: element.clientWidth, height: element.clientHeight || 480 });
      }
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [ready]);

  const data = state.data;
  const number = (value: number) => format.number(value);

  if (state.phase === "failed" && (!data || state.error !== "unavailable")) {
    const message =
      state.error === "unreadable" ? t("unreadable") : errors(state.error!, { max: "" });
    return (
      <Card className="flex flex-wrap items-center gap-3">
        <div role="alert" className="flex flex-1 items-center gap-2 text-sm text-red-700">
          <Icon name="alert" className="size-4" />
          {message}
        </div>
        <button
          type="button"
          className={buttonClass("secondary")}
          onClick={() => {
            reload();
            setAttempt((value) => value + 1);
          }}
        >
          {t("retry")}
        </button>
      </Card>
    );
  }

  if (!data) {
    return (
      <Card className="flex flex-col gap-3">
        <p role="status" className="text-sm text-muted">
          {state.phase === "preparing" ? t("preparing") : t("loading")}
        </p>
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-64 w-full" />
      </Card>
    );
  }

  const columns = data.columns ?? [];
  const rows = data.rows ?? [];
  const sheets = data.sheets ?? [];
  const notes = data.notes ?? [];
  const matched = data.matched_rows ?? 0;
  const limit = data.limit ?? query.limit;
  const page = data.page ?? 1;
  const pages = Math.max(1, Math.ceil(matched / limit));
  const busy = state.phase !== "ready";

  const columnWidths = columns.map((_, i) => widths[i] ?? WIDTH);
  const across = visibleWindow(columnWidths, scroll.left, size.width, 2);
  const down = visibleWindow(
    rows.map(() => ROW_HEIGHT),
    scroll.top,
    size.height,
    8,
  );
  const shown = columns.slice(across.start, across.end);
  const total = NUMBER_WIDTH + columnWidths.reduce((sum, width) => sum + width, 0);
  const name = (index: number) => columns[index].name || t("unnamed", { number: index + 1 });

  function sortBy(index: number) {
    if (query.sort !== index) change({ sort: index, order: "asc" });
    else if (query.order === "asc") change({ order: "desc" });
    else change({ sort: null, order: "asc" });
  }

  const resize = (index: number, width: number) =>
    setWidths((current) => ({
      ...current,
      [index]: Math.min(MAX_WIDTH, Math.max(MIN_WIDTH, width)),
    }));

  function drag(event: PointerEvent, index: number) {
    event.preventDefault();
    const from = event.clientX;
    const width = columnWidths[index];
    const move = (e: globalThis.PointerEvent) => resize(index, width + e.clientX - from);
    const end = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", end);
      window.removeEventListener("pointercancel", end);
    };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
  }

  function nudge(event: KeyboardEvent, index: number) {
    const step = { ArrowLeft: -20, ArrowRight: 20 }[event.key];
    if (!step) return;
    event.preventDefault();
    resize(index, columnWidths[index] + step);
  }

  const spacer = (width: number) => width > 0 && <td aria-hidden="true" />;

  return (
    <Card className="flex min-w-0 flex-col gap-3 !p-3 sm:!p-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="flex min-w-48 flex-1 flex-col gap-1 text-sm font-medium">
          {t("search")}
          <input
            type="search"
            value={term}
            maxLength={200}
            placeholder={t("searchHint")}
            onChange={(event) => setTerm(event.target.value)}
            className={control}
          />
        </label>
        {sheets.length > 1 && (
          <label className="flex flex-col gap-1 text-sm font-medium">
            {t("sheet")}
            <select
              value={query.sheet}
              onChange={(event) => {
                setWidths({});
                setTerm("");
                change({ sheet: Number(event.target.value), sort: null, search: "" });
              }}
              className={`${control} max-w-48`}
            >
              {sheets.map((sheet, i) => (
                <option key={sheet} value={i}>
                  {sheet}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className="flex flex-col gap-1 text-sm font-medium">
          {t("pageSize")}
          <select
            value={query.limit}
            onChange={(event) => change({ limit: Number(event.target.value) })}
            className={control}
          >
            {PAGE_SIZES.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        </label>
      </div>

      <p role="status" className="text-xs text-muted">
        {busy
          ? t("loading")
          : query.search
            ? t("matches", { count: matched, total: number(data.total_rows ?? 0) })
            : t("shape", { rows: data.total_rows ?? 0, columns: columns.length })}
      </p>
      {notes.length > 0 && (
        <details
          key={data.sheet}
          open={notes.some((note) => !note.sure)}
          className="rounded-lg border border-line p-3 text-sm"
        >
          <summary className="cursor-pointer font-semibold">{reading("heading")}</summary>
          <div className="mt-2">
            <ReadingNotes notes={notes} columnName={name} sheetName={sheets[data.sheet ?? 0] ?? ""} />
          </div>
        </details>
      )}
      {state.phase === "failed" && (
        <p role="alert" className="flex flex-wrap items-center gap-3 text-sm text-red-700">
          {errors("unavailable")}
          <button
            type="button"
            className={buttonClass("secondary")}
            onClick={() => {
              reload();
              setAttempt((value) => value + 1);
            }}
          >
            {t("retry")}
          </button>
        </p>
      )}

      {columns.length === 0 ? (
        <p className="py-8 text-center text-sm text-muted">{t("emptyFile")}</p>
      ) : (
        <div
          ref={box}
          tabIndex={0}
          role="region"
          aria-label={t("table")}
          aria-busy={busy}
          onScroll={(event) =>
            setScroll({
              top: event.currentTarget.scrollTop,
              left: event.currentTarget.scrollLeft,
            })
          }
          className={`max-h-[34rem] overflow-auto rounded-lg border border-line ${busy ? "opacity-60" : ""}`}
        >
          <table
            aria-rowcount={matched + 1}
            aria-colcount={columns.length + 1}
            className="table-fixed border-separate border-spacing-0 text-sm"
            style={{ width: total }}
          >
            <colgroup>
              <col style={{ width: NUMBER_WIDTH }} />
              {across.before > 0 && <col style={{ width: across.before }} />}
              {shown.map((_, i) => (
                <col key={across.start + i} style={{ width: columnWidths[across.start + i] }} />
              ))}
              {across.after > 0 && <col style={{ width: across.after }} />}
            </colgroup>
            <thead>
              <tr aria-rowindex={1}>
                <th
                  scope="col"
                  className="sticky top-0 left-0 z-20 border-r border-b border-line bg-canvas px-2 py-2 text-right text-xs font-semibold text-muted"
                >
                  {t("rowNumber")}
                </th>
                {spacer(across.before)}
                {shown.map((column, i) => {
                  const index = across.start + i;
                  const sorted = query.sort === index ? query.order : null;
                  return (
                    <th
                      key={index}
                      scope="col"
                      aria-colindex={index + 2}
                      aria-sort={
                        sorted === "asc" ? "ascending" : sorted ? "descending" : undefined
                      }
                      className="sticky top-0 z-10 border-r border-b border-line bg-canvas p-0 text-left align-top"
                    >
                      <button
                        type="button"
                        onClick={() => sortBy(index)}
                        title={name(index)}
                        className="flex w-full items-center gap-1 px-2 py-1.5 text-left hover:bg-brand-50"
                      >
                        <span className="min-w-0 flex-1">
                          <span className="block truncate font-semibold">{name(index)}</span>
                          <span className="block truncate text-xs font-normal text-muted">
                            {index === data.made ? t("made") : t(`types.${column.type}`)}
                          </span>
                        </span>
                        <Icon
                          name="chevron"
                          className={`size-4 ${sorted ? "text-brand-600" : "text-transparent"} ${sorted === "asc" ? "rotate-180" : ""}`}
                        />
                      </button>
                      <span
                        role="separator"
                        aria-orientation="vertical"
                        aria-label={t("resize", { name: name(index) })}
                        aria-valuenow={columnWidths[index]}
                        aria-valuemin={MIN_WIDTH}
                        aria-valuemax={MAX_WIDTH}
                        tabIndex={0}
                        onPointerDown={(event) => drag(event, index)}
                        onKeyDown={(event) => nudge(event, index)}
                        className="absolute top-0 right-0 h-full w-1.5 cursor-col-resize touch-none hover:bg-brand-600 focus:bg-brand-600"
                      />
                    </th>
                  );
                })}
                {spacer(across.after)}
              </tr>
            </thead>
            <tbody>
              {down.before > 0 && <tr aria-hidden="true" style={{ height: down.before }} />}
              {rows.slice(down.start, down.end).map((row, i) => (
                <tr
                  key={row.n}
                  aria-rowindex={(page - 1) * limit + down.start + i + 2}
                  style={{ height: ROW_HEIGHT }}
                >
                  <th
                    scope="row"
                    className="sticky left-0 border-r border-b border-line bg-canvas px-2 text-right text-xs font-normal text-muted"
                  >
                    {row.n}
                  </th>
                  {spacer(across.before)}
                  {shown.map((column, j) => {
                    const value = row.values[across.start + j];
                    const numeric = column.type === "integer" || column.type === "decimal";
                    return (
                      <td
                        key={across.start + j}
                        aria-colindex={across.start + j + 2}
                        title={value ?? undefined}
                        className={`h-9 truncate border-r border-b border-line px-2 whitespace-pre ${numeric ? "text-right tabular-nums" : ""}`}
                      >
                        {value === null || value === undefined ? (
                          <span className="rounded bg-canvas px-1 text-xs text-muted">
                            {t("null")}
                          </span>
                        ) : value === "" ? (
                          <span className="text-xs text-muted italic">{t("blank")}</span>
                        ) : (
                          value.replace(/\s*\n\s*/g, " ")
                        )}
                      </td>
                    );
                  })}
                  {spacer(across.after)}
                </tr>
              ))}
              {down.after > 0 && <tr aria-hidden="true" style={{ height: down.after }} />}
            </tbody>
          </table>
          {rows.length === 0 && (
            <p className="sticky left-0 py-8 text-center text-sm text-muted">
              {query.search ? t("noMatches") : t("noRows")}
            </p>
          )}
        </div>
      )}

      {matched > 0 && (
        <nav aria-label={t("pagination")} className="flex flex-wrap items-center gap-2">
          <span className="flex-1 text-xs text-muted">
            {t("page", { page: number(page), pages: number(pages) })}
          </span>
          {(
            [
              ["first", 1, page === 1],
              ["previous", page - 1, page === 1],
              ["next", page + 1, page >= pages],
              ["last", pages, page >= pages],
            ] as const
          ).map(([label, target, disabled]) => (
            <button
              key={label}
              type="button"
              disabled={disabled}
              onClick={() => change({ page: target })}
              className={buttonClass("secondary", "!px-3")}
            >
              {t(label)}
            </button>
          ))}
        </nav>
      )}

      {columns.length > 0 && (
        <details className="text-sm">
          <summary className="cursor-pointer font-semibold">
            {t("columnList", { count: columns.length })}
          </summary>
          <ul className="mt-2 grid max-h-64 gap-x-6 gap-y-1 overflow-auto sm:grid-cols-2 lg:grid-cols-3">
            {columns.map((column, i) => (
              <li key={i} className="flex min-w-0 justify-between gap-2">
                <span className="truncate">{name(i)}</span>
                <span className="shrink-0 text-muted">{t(`types.${column.type}`)}</span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </Card>
  );
}
