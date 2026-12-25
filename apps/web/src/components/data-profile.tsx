"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useState } from "react";

import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import { fileSize } from "@/lib/format";
import type { DataProfile as Profile } from "@dataanalix/shared-types";

import { Badge } from "./badge";
import { buttonClass } from "./button";
import { Card, Section } from "./card";
import { Icon } from "./icons";
import { Skeleton } from "./states";

const POLL_MS = 1500;
/** A very wide file shows this many columns and findings until asked for the rest. */
const FIRST = 50;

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
          <p role="status" className="text-sm text-muted">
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
              className="min-h-10 max-w-48 rounded-lg border border-field bg-surface px-3 text-sm"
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
      <Report key={chosen} sheet={sheet} sizeBytes={sizeBytes} />
    </Section>
  );
}

function Report({ sheet, sizeBytes }: { sheet: Sheet; sizeBytes: number | null }) {
  const t = useTranslations("profile");
  const types = useTranslations("preview");
  const format = useFormatter();
  const [allFindings, setAllFindings] = useState(false);
  const [allColumns, setAllColumns] = useState(false);

  const number = (value: number) => format.number(value, { maximumFractionDigits: 4 });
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
  const describe = (finding: Finding) =>
    t(`finding.${finding.code}`, {
      count: finding.count,
      percent: percent(finding.percent),
      type: finding.expected ? types(`types.${finding.expected}`) : "",
    });

  const overview: [string, string][] = [
    [t("rows"), format.number(sheet.rows)],
    [t("columns"), format.number(sheet.columns.length)],
    [t("complete"), sheet.complete_percent === null ? "—" : percent(sheet.complete_percent)],
    [
      t("duplicates"),
      `${format.number(sheet.duplicate_rows)} (${percent(sheet.duplicate_percent)})`,
    ],
    [t("fileSize"), sizeBytes === null ? "—" : fileSize(format, sizeBytes)],
    [t("textSize"), fileSize(format, sheet.text_bytes)],
  ];

  if (sheet.columns.length === 0) {
    return (
      <Card>
        <p className="text-center text-sm text-muted">{t("emptySheet")}</p>
      </Card>
    );
  }

  return (
    <>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {overview.map(([label, value]) => (
          <Card key={label} className="!p-3">
            <dt className="text-xs text-muted">{label}</dt>
            <dd className="text-lg font-semibold tabular-nums">{value}</dd>
          </Card>
        ))}
      </dl>

      <Card className="flex flex-col gap-3">
        <h3 className="font-semibold">{t("quality")}</h3>
        <p className="text-sm text-muted">{t("qualityNote")}</p>
        {findings.length === 0 && sheet.duplicate_rows === 0 ? (
          <p className="text-sm">{t("nothingFound")}</p>
        ) : (
          <ul className="flex flex-col divide-y divide-line text-sm">
            {sheet.duplicate_rows > 0 && (
              <li className="py-2">
                <span className="font-medium">{t("wholeRows")}</span>{" "}
                {t("duplicateFinding", {
                  count: sheet.duplicate_rows,
                  percent: percent(sheet.duplicate_percent),
                })}
                <span className="block text-xs text-muted">
                  {t("duplicateRows", { value: sheet.duplicate_examples.join(", ") })}
                </span>
                {sheet.key_column === null && (
                  <span className="block text-xs text-muted">{t("duplicatesUsual")}</span>
                )}
              </li>
            )}
            {findings.slice(0, allFindings ? undefined : FIRST).map(({ column, finding }, i) => (
              <li key={i} className="py-2 break-words">
                <span className="font-medium">{column}:</span> {describe(finding)}
                {finding.examples.length > 0 && (
                  <span className="block text-xs whitespace-pre-wrap text-muted">
                    {finding.examples
                      .map((example) =>
                        t("example", {
                          row: example.row,
                          value: JSON.stringify(example.value),
                        }),
                      )
                      .join(" · ")}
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
          <p className="text-xs text-muted">
            {t("unchecked", { value: unchecked.join(", ") })}
          </p>
        )}
      </Card>

      <Card className="flex flex-col gap-3 !p-0">
        <div tabIndex={0} role="region" aria-label={t("columnTable")} className="overflow-x-auto">
          <table className="w-full min-w-[44rem] text-left text-sm">
            <thead className="bg-canvas text-xs text-muted">
              <tr>
                {(["column", "type", "missing", "unique", "statistics"] as const).map((label) => (
                  <th key={label} scope="col" className="px-3 py-2 font-semibold">
                    {t(label)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sheet.columns.slice(0, allColumns ? undefined : FIRST).map((column, i) => (
                <tr key={i} className="border-t border-line align-top">
                  <th scope="row" className="max-w-48 px-3 py-2 font-medium break-words">
                    {name(column, i)}
                  </th>
                  <td className="px-3 py-2">{types(`types.${column.type}`)}</td>
                  <td className="px-3 py-2 tabular-nums">
                    {format.number(column.missing)} ({percent(column.missing_percent)})
                    <span aria-hidden="true" className="mt-1 block h-1.5 w-28 rounded bg-canvas">
                      <span
                        className="block h-full rounded bg-brand-600"
                        style={{ width: `${column.missing_percent}%` }}
                      />
                    </span>
                    {column.findings.some(
                      (f) => f.code === "high_missing" || f.code === "all_missing",
                    ) && <Badge tone="wait">{t("highMissing")}</Badge>}
                    {column.missing > 0 && (
                      <span className="block text-xs text-muted">
                        {t("missingKinds", {
                          nulls: column.nulls,
                          empties: column.empties,
                          blanks: column.blanks,
                        })}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2 tabular-nums">{format.number(column.unique)}</td>
                  <td className="px-3 py-2">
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
            className={buttonClass("secondary", "m-3 self-start")}
            onClick={() => setAllColumns(true)}
          >
            {t("showAll", { count: sheet.columns.length })}
          </button>
        )}
      </Card>
    </>
  );
}

function Statistics({ column, number }: { column: Column; number: (value: number) => string }) {
  const t = useTranslations("profile");
  const types = useTranslations("preview");
  const { numeric, date } = column;
  const value = (stat: number | null) => (stat === null ? "—" : number(stat));

  const facts: [string, string][] = numeric
    ? [
        [t("mean"), value(numeric.mean)],
        [t("median"), value(numeric.median)],
        [t("min"), numeric.min],
        [t("max"), numeric.max],
        [t("stddev"), value(numeric.stddev)],
      ]
    : date
      ? [
          [t("dateFormat"), date.formats.join(", ")],
          [t("earliest"), date.min.replace("T", " ")],
          [t("latest"), date.max.replace("T", " ")],
        ]
      : [];

  return (
    <div className="flex flex-col gap-1">
      {column.read_as && (numeric || date) && (
        <span className="text-xs text-muted">
          {t("readAs", { type: types(`types.${column.read_as}`), count: column.excluded })}
        </span>
      )}
      {facts.length > 0 && (
        <dl className="grid grid-cols-[auto_1fr] gap-x-3 text-xs">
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
          <span className="text-xs text-muted">{t("mostFrequent")}</span>
          <ul className="text-xs">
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
        <span className="text-xs text-muted">{t("noRepeats")}</span>
      )}
    </div>
  );
}
