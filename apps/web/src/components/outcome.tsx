import { useFormatter, useTranslations } from "next-intl";

import {
  outcomeOf,
  profitName,
  type Cell,
  type Column,
  type Measure,
  type OutcomeWord,
} from "@/lib/outcome";
import { NOTHING } from "@/lib/format";

import { Line } from "./desk/line";
import { Bars, Change } from "./desk/marks";
import { useDeskWords } from "./desk/words";
import { Fold } from "./ui";

const FUNCTIONS = ["count", "unique", "sum", "mean", "median", "min", "max", "variance", "std_dev"] as const;
/** As many bars as are read at a glance; the table has the rest. */
const SHOWN = 12;

/** A result is stored for years, and may be older than what is read here: then it says so. */
function readable<T>(read: () => T): T | null {
  try {
    return read();
  } catch {
    return null;
  }
}

/** Names for a result in the reader's language, with the file's own names of columns. */
function useNaming(columns: Column[]) {
  const t = useTranslations("outcome");
  const words = useDeskWords();
  const format = useFormatter();
  const exact = (value: number) =>
    format.number(value, {
      maximumFractionDigits: Math.abs(value) < 1 ? 4 : 2,
      useGrouping: "always",
    });
  const column = (index: number) => {
    const name = columns.find((one) => one.index === index)?.name;
    // What the profit is made of stands once, in the line about what was counted.
    return name === undefined ? t("column", { number: index + 1 }) : (profitName(name) ?? name);
  };
  const measure = ({ fn, column: at }: Measure) => {
    if (at === null) return t("words.rows");
    const known = (FUNCTIONS as readonly string[]).includes(fn) ? (fn as "sum") : null;
    return known ? t(`fn.${known}`, { name: column(at) }) : column(at);
  };
  const group = (key: string | null, period?: string | null) =>
    key !== null && period ? words.point(key, period) : words.name(key);
  const say = {
    column,
    measure,
    group,
    range: (from: number, to: number) => t("range", { from: exact(from), to: exact(to) }),
    word: (key: OutcomeWord) => t(`words.${key}`),
    average: (of: Measure, period: string) =>
      t(`average.${period as "day"}`, {
        name: of.fn === "sum" && of.column !== null ? column(of.column) : measure(of),
      }),
    over: (name: string, count: number, period: string) => t(`over.${period as "day"}`, { name, count }),
  };
  return { t, words, exact, say };
}

/**
 * What was calculated, as people read it. The same for an answer of the assistant and for the log:
 * figures first, then the picture, and every number in a table one tap away.
 */
export function Outcome({
  operation,
  data,
  columns,
  average,
}: {
  operation: string | null | undefined;
  data: unknown;
  columns: Column[];
  /** The period whose average was asked for. */
  average?: string | null;
}) {
  const { t, words, exact, say } = useNaming(columns);
  const outcome = readable(() => outcomeOf(operation, data, say, average));
  if (!outcome) return data ? <p className="text-muted">{t("unreadable")}</p> : null;
  const { figures, line, lists, table } = outcome;
  const write = (cell: Cell, kind: string) =>
    cell === null || cell === undefined
      ? NOTHING
      : typeof cell === "string"
        ? cell
        : kind === "percent"
          ? words.percent(cell)
          : kind === "change"
            ? `${cell > 0 ? "+" : cell < 0 ? "−" : ""}${words.percent(cell)}`
            : exact(cell);
  const picture = !!line || lists.some((list) => list.bars.length > 0);
  const everything = table && (
    <Table head={table.head} rows={table.rows.map((row) => row.map((cell, n) => write(cell, table.kinds[n])))} />
  );
  const more = table?.left ? <p className="px-1 text-xs text-muted">{t("left", { count: table.left })}</p> : null;

  return (
    <div className="flex min-w-0 flex-col gap-4">
      {figures.length > 0 && (
        <dl className="flex flex-wrap gap-x-10 gap-y-3">
          {figures.map((figure, n) => (
            <div key={n} className="min-w-0">
              <dt className="text-sm break-words text-muted">{figure.label}</dt>
              <dd className={`figure font-bold break-words ${n === 0 ? "text-4xl" : "text-2xl"}`}>
                {figure.value === null ? (
                  NOTHING
                ) : figure.kind === "change" ? (
                  <Change percent={figure.value} words={words} />
                ) : (
                  write(figure.value, figure.kind ?? "number")
                )}
              </dd>
              {figure.note && (
                <dd className="text-sm text-muted">{t(figure.note, { count: figure.part ?? 0 })}</dd>
              )}
            </div>
          ))}
        </dl>
      )}

      {line && <Line points={line.points} period={line.period} />}

      {lists.length > 0 && (
        <div className={lists.length > 1 ? "grid min-w-0 gap-5 md:grid-cols-2" : "min-w-0"}>
          {lists.map((list, n) => {
            const shown = list.bars.slice(0, SHOWN);
            const left = list.bars.length - shown.length + (table ? 0 : (list.left ?? 0));
            return (
              <div key={n} className="min-w-0">
                {list.title && <h4 className="mb-1 px-2 text-sm font-medium text-muted">{list.title}</h4>}
                <Bars rows={shown} words={words} write={exact} />
                {left > 0 && !table && <p className="px-2 text-xs text-muted">{t("left", { count: left })}</p>}
              </div>
            );
          })}
        </div>
      )}

      {everything &&
        (picture ? (
          <Fold label={t("asTable")}>
            {everything}
            {more}
          </Fold>
        ) : (
          <>
            {everything}
            {more}
          </>
        ))}
    </div>
  );
}

function Table({ head, rows }: { head: string[]; rows: string[][] }) {
  return (
    <div className="max-h-96 overflow-auto rounded-lg border border-line">
      <table className="figure w-full text-left text-sm">
        <thead className="sticky top-0 bg-canvas">
          <tr>
            {head.map((title, n) => (
              <th key={n} scope="col" className={`px-3 py-2 font-semibold ${n ? "text-right" : ""}`}>
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, n) => (
            <tr key={n} className="border-t border-line">
              {row.map((cell, at) =>
                at === 0 ? (
                  <th key={at} scope="row" className="max-w-56 px-3 py-2 font-medium break-words">
                    {cell}
                  </th>
                ) : (
                  <td key={at} className="px-3 py-2 text-right whitespace-nowrap">
                    {cell}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

