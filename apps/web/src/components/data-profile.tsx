"use client";

import Link from "next/link";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import { NOTHING, fileSize } from "@/lib/format";
import type { DataProfile as Profile } from "@dataanalix/shared-types";

import { Badge } from "./badge";
import { buttonClass, fieldClass } from "./button";
import { Card, Section } from "./card";
import { useDeskWords } from "./desk/words";
import { Icon } from "./icons";
import { Skeleton } from "./states";

const POLL_MS = 1500;
/** A very wide file shows this many columns and findings until asked for the rest. */
const FIRST = 50;
/** A cell of the table of columns, which is a line of a card on a phone. */
const CELL = "max-sm:block sm:px-6 sm:py-3";

type Sheet = NonNullable<Profile["sheets"]>[number];
type Column = Sheet["columns"][number];
type Finding = Column["findings"][number];
type State =
  | { phase: "loading" | "preparing" }
  | { phase: "ready"; sheets: Sheet[] }
  | { phase: "failed"; error: ErrorKey | "unreadable" };

export function DataProfile({
  datasetId,
  sizeBytes,
}: {
  datasetId: string;
  sizeBytes: number | null;
}) {
  const t = useTranslations("profile");
  const errors = useTranslations("errors");
  const [state, setState] = useState<State>({ phase: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [chosen, setChosen] = useState(0);

  useEffect(() => {
    const stop = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const fail = (error: ErrorKey | "unreadable") => setState({ phase: "failed", error });

    async function load() {
      try {
        const response = await fetch(`/api/datasets/${datasetId}/profile`, {
          signal: stop.signal,
        });
        const body = await response.json();
        if (!response.ok) return fail(apiErrorKey(String(body?.error?.code ?? "")));
        if (body.status === "preparing") {
          setState({ phase: "preparing" });
          timer = setTimeout(load, POLL_MS);
        } else if (body.status === "failed") {
          const code = String(body.error_code);
          if (code === "unavailable") fail("unavailable");
          else fail(code === "failed" ? "unreadable" : apiErrorKey(code));
        } else {
          setState({ phase: "ready", sheets: body.sheets });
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
  }, [datasetId, attempt]);

  if (state.phase === "failed") {
    return (
      <Section title={t("title")}>
        <Card className="flex flex-wrap items-center gap-3">
          <div role="alert" className="flex flex-1 items-center gap-2 text-sm text-red-700">
            <Icon name="alert" className="size-4" />
            {state.error === "unreadable" ? t("unreadable") : errors(state.error, { max: "" })}
          </div>
          <button
            type="button"
            className={buttonClass("secondary")}
            onClick={() => {
              setState({ phase: "loading" });
              setAttempt((value) => value + 1);
            }}
          >
            {t("retry")}
          </button>
        </Card>
      </Section>
    );
  }

  if (state.phase !== "ready") {
    return (
      <Section title={t("title")}>
        <Card className="flex flex-col gap-3">
          <p role="status" className="text-muted">
            {state.phase === "preparing" ? t("preparing") : t("loading")}
          </p>
          <Skeleton className="h-20 w-full" />
        </Card>
      </Section>
    );
  }

  const sheet = state.sheets[chosen];
  if (!sheet) return null;

  return (
    <Section
      title={t("title")}
      action={
        state.sheets.length > 1 && (
          <label className="flex items-center gap-2 text-sm">
            {t("sheet")}
            <select
              value={chosen}
              onChange={(event) => setChosen(Number(event.target.value))}
              className={`${fieldClass} max-w-48`}
            >
              {state.sheets.map((option, i) => (
                <option key={option.name} value={i}>
                  {option.name}
                </option>
              ))}
            </select>
          </label>
        )
      }
    >
      <Report key={chosen} datasetId={datasetId} sheet={sheet} sizeBytes={sizeBytes} />
    </Section>
  );
}

function Report({
  datasetId,
  sheet,
  sizeBytes,
}: {
  datasetId: string;
  sheet: Sheet;
  sizeBytes: number | null;
}) {
  const t = useTranslations("profile");
  const cleaning = useTranslations("cleaning");
  const types = useTranslations("preview");
  const format = useFormatter();
  const locale = useLocale();
  const [allFindings, setAllFindings] = useState(false);
  const [allColumns, setAllColumns] = useState(false);

  const number = (value: number) =>
    format.number(value, { maximumFractionDigits: Math.abs(value) < 1 ? 4 : 2 });
  const percent = (value: number) =>
    format.number(value / 100, { style: "percent", maximumFractionDigits: 2 });
  const name = (column: Column, index: number) =>
    column.name || types("unnamed", { number: index + 1 });

  const findings = sheet.columns.flatMap((column, index) =>
    column.findings.map((finding) => ({ column: name(column, index), finding })),
  );
  const unchecked = sheet.columns.flatMap((column, index) =>
    column.unchecked.length ? [name(column, index)] : [],
  );
  const toClean =
    findings.length > 0 ||
    sheet.duplicate_rows > 0 ||
    sheet.columns.some((column) => column.missing > 0);
  const describe = (finding: Finding) =>
    t(`finding.${finding.code}`, {
      count: finding.count,
      percent: percent(finding.percent),
      type: finding.expected ? types(`types.${finding.expected}`) : "",
    });

  const overview: [string, string][] = [
    [t("rows"), format.number(sheet.rows)],
    [t("columns"), format.number(sheet.columns.length)],
    [t("complete"), sheet.complete_percent === null ? NOTHING : percent(sheet.complete_percent)],
    [t("duplicates"), format.number(sheet.duplicate_rows)],
    [t("fileSize"), sizeBytes === null ? NOTHING : fileSize(format, sizeBytes, locale)],
  ];

  if (sheet.columns.length === 0) {
    return (
      <Card>
        <p className="text-muted">{t("emptySheet")}</p>
      </Card>
    );
  }

  return (
    <>
      <Card>
        <dl className="grid grid-cols-2 gap-4 sm:grid-cols-5">
          {overview.map(([label, value]) => (
            <div key={label}>
              <dt className="text-sm text-muted">{label}</dt>
              <dd className="figure mt-0.5 text-xl font-bold tracking-tight">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>

      <Card className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 flex-1 basis-60">
            <h3 className="text-lg font-semibold">{t("quality")}</h3>
            <p className="text-sm text-muted">{t("qualityNote")}</p>
          </div>
          {toClean && (
            <Link href={`/datasets/${datasetId}/clean`} className={buttonClass("secondary")}>
              {cleaning("open")}
            </Link>
          )}
        </div>
        {findings.length === 0 && sheet.duplicate_rows === 0 ? (
          <p>{t("nothingFound")}</p>
        ) : (
          <ul className="flex flex-col divide-y divide-line text-sm">
            {sheet.duplicate_rows > 0 && (
              <li className="py-3">
                <span className="block font-semibold">{t("wholeRows")}</span>
                {t("duplicateFinding", {
                  count: sheet.duplicate_rows,
                  percent: percent(sheet.duplicate_percent),
                })}
                <span className="block text-muted">
                  {t("duplicateRows", { value: sheet.duplicate_examples.join(", ") })}
                </span>
                {sheet.key_column === null && (
                  <span className="block text-muted">{t("duplicatesUsual")}</span>
                )}
              </li>
            )}
            {findings.slice(0, allFindings ? undefined : FIRST).map(({ column, finding }, i) => (
              <li key={i} className="py-3 break-words">
                <span className="block font-semibold">{column}</span>
                <span className="first-letter:uppercase">{describe(finding)}</span>
                {finding.examples.length > 0 && (
                  <span className="block whitespace-pre-wrap text-muted">
                    {finding.examples
                      .map((example) =>
                        t("example", {
                          row: example.row,
                          value: JSON.stringify(example.value),
                        }),
                      )
                      .join("; ")}
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
        {findings.length > FIRST && !allFindings && (
          <button
            type="button"
            className={buttonClass("secondary", "self-start")}
            onClick={() => setAllFindings(true)}
          >
            {t("showAll", { count: findings.length })}
          </button>
        )}
        {unchecked.length > 0 && (
          <p className="text-sm text-muted">
            {t("unchecked", { value: unchecked.join(", ") })}
          </p>
        )}
      </Card>

      <section className="glass flex min-w-0 flex-col gap-2 overflow-hidden rounded-card pb-2">
        <h3 className="px-5 pt-5 text-lg font-semibold sm:px-6">{t("columnTable")}</h3>
        <div tabIndex={0} role="region" aria-label={t("columnTable")} className="overflow-x-auto">
          {/* On a phone each column is a small card: the roles say that it is still a table. */}
          <table role="table" className="w-full text-left text-sm max-sm:block sm:min-w-[44rem]">
            <thead className="text-muted max-sm:hidden">
              <tr>
                {(["column", "type", "missing", "unique", "statistics"] as const).map((label) => (
                  <th key={label} scope="col" className="px-6 py-2.5 font-medium whitespace-nowrap">
                    {t(label)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody role="rowgroup" className="max-sm:block">
              {sheet.columns.slice(0, allColumns ? undefined : FIRST).map((column, i) => (
                <tr
                  key={i}
                  role="row"
                  className="border-t border-line align-top max-sm:grid max-sm:grid-cols-[minmax(0,1fr)_auto] max-sm:gap-x-4 max-sm:gap-y-1.5 max-sm:px-5 max-sm:py-4"
                >
                  <th scope="row" className={`font-semibold break-words sm:max-w-48 ${CELL}`}>
                    {name(column, i)}
                  </th>
                  <td role="cell" className={`max-sm:text-muted ${CELL}`}>
                    {types(`types.${column.type}`)}
                  </td>
                  <td role="cell" className={`figure ${CELL}`}>
                    <span className="text-muted sm:hidden">{t("missing")}: </span>
                    {format.number(column.missing)} ({percent(column.missing_percent)})
                    <span aria-hidden="true" className="mt-1.5 block h-1.5 w-28 overflow-hidden rounded-full bg-mark-soft max-sm:hidden">
                      <span
                        className="block h-full rounded-full bg-mark"
                        style={{ width: `${column.missing_percent}%` }}
                      />
                    </span>
                    {column.findings.some(
                      (f) => f.code === "high_missing" || f.code === "all_missing",
                    ) && <Badge tone="wait">{t("highMissing")}</Badge>}
                    {column.missing > 0 && (
                      <span className="block text-muted">
                        {t("missingKinds", {
                          nulls: column.nulls,
                          empties: column.empties,
                          blanks: column.blanks,
                        })}
                      </span>
                    )}
                  </td>
                  <td role="cell" className={`figure ${CELL}`}>
                    <span className="text-muted sm:hidden">{t("unique")}: </span>
                    {format.number(column.unique)}
                  </td>
                  <td role="cell" className={`max-sm:col-span-2 ${CELL}`}>
                    <Statistics column={column} number={number} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {sheet.columns.length > FIRST && !allColumns && (
          <button
            type="button"
            className={buttonClass("secondary", "mx-4 my-2 self-start sm:mx-6")}
            onClick={() => setAllColumns(true)}
          >
            {t("showAll", { count: sheet.columns.length })}
          </button>
        )}
      </section>
    </>
  );
}

/** "DD.MM.YYYY" by an example, which needs no letters for a day or a year in any language. */
function asWritten(pattern: string, iso: string) {
  const [year, month, day, hour = "00", minute = "00"] = iso.split(/[-T:]/);
  return pattern
    .replace("YYYY", year)
    .replace("DD", day)
    .replace("HH:MM", `${hour}:${minute}`)
    .replace("MM", month);
}

function Statistics({ column, number }: { column: Column; number: (value: number) => string }) {
  const t = useTranslations("profile");
  const types = useTranslations("preview");
  const { day } = useDeskWords();
  const { numeric, date } = column;
  const moment = (iso: string) => {
    const [date, time] = iso.split("T");
    return time ? `${day(date, true)}, ${time.slice(0, 5)}` : day(date, true);
  };
  const value = (stat: number | null) => (stat === null ? NOTHING : number(stat));
  /** Kept as text, for it may have more digits than a number can hold. */
  const exact = (text: string) =>
    Math.abs(Number(text)) <= Number.MAX_SAFE_INTEGER ? number(Number(text)) : text;

  const facts: [string, string][] = numeric
    ? [
        [t("mean"), value(numeric.mean)],
        [t("median"), value(numeric.median)],
        [t("min"), exact(numeric.min)],
        [t("max"), exact(numeric.max)],
        [t("stddev"), value(numeric.stddev)],
      ]
    : date
      ? [
          [t("dateFormat"), date.formats.map((pattern) => asWritten(pattern, date.max)).join("; ")],
          [t("earliest"), moment(date.min)],
          [t("latest"), moment(date.max)],
        ]
      : [];

  return (
    <div className="flex flex-col gap-1">
      {column.read_as && (numeric || date) && (
        <span className="text-muted">
          {t("readAs", { type: types(`types.${column.read_as}`), count: column.excluded })}
        </span>
      )}
      {facts.length > 0 && (
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-0.5">
          {facts.map(([label, text]) => (
            <div key={label} className="contents">
              <dt className="text-muted">{label}</dt>
              <dd className="tabular-nums">{text}</dd>
            </div>
          ))}
        </dl>
      )}
      {!numeric && !date && column.top.length > 0 && (
        <>
          <span className="text-muted">{t("mostFrequent")}</span>
          <ul>
            {column.top.map((top) => (
              <li key={top.value} className="flex max-w-72 justify-between gap-3">
                <span className="truncate">{top.value}</span>
                <span className="text-muted tabular-nums">{number(top.count)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {!numeric && !date && column.top.length === 0 && column.unique > 0 && (
        <span className="text-muted">{t("noRepeats")}</span>
      )}
    </div>
  );
}
