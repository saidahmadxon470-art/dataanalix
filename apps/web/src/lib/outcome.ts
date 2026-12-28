/**
 * What a calculation of the engine found, in the shape a page shows it: big figures, a line over
 * time, bars, and a table with everything. The engine names its parts for programs ("totals",
 * "fn", "column 5"); here they get the names the file gives them. No number is changed.
 */
export type Measure = { fn: string; column: number | null };
export type Column = { index: number; name: string };
export type Cell = string | number | null;

/** Our server names the profit it works out after its sum: "Foyda (Summa − Tannarxi × Soni)". */
const WORKED_OUT = /^(\S+) \(.+ − .+\)$/;
/** The word before that sum, or null for a column that the file has itself. */
export const profitName = (column: string) => WORKED_OUT.exec(column)?.[1] ?? null;

/** What is needed to put names to numbers; the page gives it in the reader's language. */
export type Naming = {
  measure: (measure: Measure) => string;
  column: (index: number) => string;
  /** A group: a name from the file, or a stretch of time. */
  group: (key: string | null, period?: string | null) => string;
  range: (from: number, to: number) => string;
  word: (key: OutcomeWord) => string;
  /** What is told of an average day, month or receipt: "Sales on an average day". */
  average: (measure: Measure, period: string) => string;
  /** A name with the days or months that its average is made of: "Center (169 days)". */
  over: (name: string, count: number, period: string) => string;
};
/** What a day, a week or a month comes to, for each of the other names if there are any. */
export type Average = Measure & {
  key?: (string | null)[];
  per: string;
  periods: number;
  average: number;
};
export type OutcomeWord =
  | "rows" | "share" | "total" | "name" | "change" | "highest" | "lowest" | "difference"
  | "different" | "repeated" | "matching" | "unusual" | "usualFrom" | "usualTo" | "row"
  | "together" | "pair" | "ratio" | "average" | "median" | "filled" | "empty" | "mostOften"
  | "quarterLow" | "quarterHigh" | "points" | "receipts";

type Kind = "number" | "percent" | "change";
export type Figure = { label: string; value: number | null; kind?: Kind; note?: "ofAll"; part?: number };
export type Bar = { label: string; value: number | null; share?: number | null };
export type Outcome = {
  figures: Figure[];
  line?: { period: string; points: { label: string; value: number; rows: number; partial: boolean }[] };
  lists: { title?: string; bars: Bar[]; left?: number }[];
  table?: { head: string[]; kinds: (Kind | "text")[]; rows: Cell[][]; left?: number };
};

const ADDS_UP = ["sum", "count"];
const iso = (day: Date) => day.toISOString().slice(0, 10);

/** The week, month, quarter or year of a day, written as the engine writes it. */
export function periodOf(day: string, period: string): string {
  const [year, month] = day.split("-");
  if (period === "month") return `${year}-${month}`;
  if (period === "quarter") return `${year}-Q${Math.ceil(Number(month) / 3)}`;
  if (period === "year") return year;
  if (period !== "week") return day;
  const thursday = new Date(`${day}T00:00:00Z`);
  thursday.setUTCDate(thursday.getUTCDate() + 3 - ((thursday.getUTCDay() + 6) % 7));
  const start = Date.UTC(thursday.getUTCFullYear(), 0, 1);
  const week = Math.floor((thursday.getTime() - start) / 86_400_000 / 7) + 1;
  return `${thursday.getUTCFullYear()}-W${String(week).padStart(2, "0")}`;
}

const nextTo = (day: string, by: number) => {
  const moment = new Date(`${day}T00:00:00Z`);
  moment.setUTCDate(moment.getUTCDate() + by);
  return iso(moment);
};

/** Whether the data begin after the start of the first period, and end before the end of the last. */
function edges(period: string, first?: string | null, last?: string | null) {
  if (period === "day" || !first || !last) return { start: false, end: false };
  const same = (day: string, by: number) => periodOf(nextTo(day, by), period) === periodOf(day, period);
  return { start: same(first, -1), end: same(last, 1) };
}

/* eslint-disable @typescript-eslint/no-explicit-any -- results are stored JSON of many shapes */
type Data = any;

/** Whether these can be told as parts of a whole. With a loss among them they cannot. */
const areParts = (values: (number | null)[]) => values.every((value) => (value ?? 0) >= 0);

function grouped(data: Data, say: Naming, names: string[] = data.measures.map(say.measure)): Outcome {
  const measures: Measure[] = data.measures;
  const keys: { column: number; period: string | null }[] = data.group_by;
  if (keys.length === 0) {
    return { figures: names.map((label, n) => ({ label, value: data.totals[n] })), lists: [] };
  }
  const adds = ADDS_UP.includes(measures[0].fn);
  const figures: Figure[] = adds ? [{ label: names[0], value: data.totals[0] }] : [];
  const left = data.group_count - data.groups.length;
  const shares =
    adds &&
    areParts(data.groups.map((group: Data) => group.values[0])) &&
    data.groups.some((group: Data) => group.shares?.[0] != null);
  const table: Outcome["table"] = {
    head: [...keys.map((key) => say.column(key.column)), ...names, ...(shares ? [say.word("share")] : [])],
    kinds: [...keys.map(() => "text" as const), ...names.map(() => "number" as const), ...(shares ? ["percent" as const] : [])],
    rows: data.groups.map((group: Data) => [
      ...group.key.map((key: string | null, n: number) => say.group(key, keys[n].period)),
      ...group.values,
      ...(shares ? [group.shares[0]] : []),
    ]),
    left,
  };
  if (keys.length > 1) return { figures, lists: [], table };
  const [{ period }] = keys;
  const dated = data.groups.filter((group: Data) => group.key[0] !== null && group.values[0] !== null);
  // The three best days are a list; a line would join days that have others between them.
  if (period && left === 0 && dated.length > 2) {
    // Groups come in the order of time, unless they were asked for by size.
    const inTime = [...dated].sort((a: Data, b: Data) => (a.key[0] < b.key[0] ? -1 : 1));
    return {
      figures,
      lists: [],
      line: {
        period,
        points: inTime.map((group: Data) => ({
          label: group.key[0], value: group.values[0], rows: 0, partial: false,
        })),
      },
      table,
    };
  }
  const bars: Bar[] = data.groups.map((group: Data) => ({
    label: say.group(group.key[0], period),
    value: group.values[0],
    share: shares ? group.shares[0] : null,
  }));
  return { figures, lists: [{ bars, left }], table };
}

/** One measure by another: the average receipt is what was sold by the number of receipts. */
function divided(data: Data, say: Naming, ofReceipt: boolean): Outcome {
  const { numerator, denominator } = data as { numerator: Measure; denominator: Measure };
  const names = ofReceipt
    ? [say.average(numerator, "receipt"), say.measure(numerator), say.word("receipts")]
    : [say.word("ratio"), say.measure(numerator), say.measure(denominator)];
  const values = ({ ratio, numerator: over, denominator: under }: Data) => [
    ofReceipt && Math.abs(ratio ?? 0) >= 1000 ? Math.round(ratio) : ratio, over, under,
  ];
  const figures = values(data.overall).map((value, n) => ({ label: names[n], value }));
  if (data.group_by.length === 0) return { figures, lists: [] };
  const groups = data.groups.map((group: Data) => ({ key: [group.key].flat(), values: values(group) }));
  const measures = [{ fn: "ratio", column: null }, numerator, denominator];
  const count = data.group_count ?? groups.length;
  return { ...grouped({ ...data, measures, groups, group_count: count }, say, names), figures };
}

/**
 * The question was about an average day or month, so that comes first. For each branch or good it
 * takes the place of its days, of which there are hundreds and which nobody asked for.
 */
function asAsked(outcome: Outcome, data: Data, say: Naming, period: string): Outcome {
  const told = ((data.averages ?? []) as Average[]).filter((one) => one.per === period);
  if (told.length === 0) return outcome;
  // A hundredth of a sum says nothing in an average of thousands.
  const value = ({ average }: Average) => (Math.abs(average) < 1000 ? average : Math.round(average));
  if (told.some((one) => !one.key)) {
    const figures = told.map((one) => ({ label: say.average(one, period), value: value(one) }));
    return { ...outcome, figures: [...figures, ...outcome.figures] };
  }
  const same = (a: Average, b: Average) => a.fn === b.fn && a.column === b.column;
  const measures = told.filter((one, n) => told.findIndex((other) => same(one, other)) === n);
  const names = new Map<string, Average[]>();
  for (const one of told) {
    const key = JSON.stringify(one.key);
    names.set(key, [...(names.get(key) ?? []), one]);
  }
  const label = (one: Average) =>
    say.over(one.key!.map((key) => say.group(key)).join(", "), one.periods, period);
  const others = (data.group_by as { column: number; period: string | null }[]).filter((key) => !key.period);
  return {
    figures: [],
    lists: measures.map((measure) => ({
      title: say.average(measure, period),
      bars: told.filter((one) => same(one, measure)).map((one) => ({ label: label(one), value: value(one) })),
    })),
    table: {
      head: [others.map((key) => say.column(key.column)).join(", "), ...measures.map((one) => say.average(one, period))],
      kinds: ["text", ...measures.map(() => "number" as const)],
      rows: [...names.values()].map((of) => [
        label(of[0]),
        ...measures.map((measure) => of.find((one) => same(one, measure))?.average ?? null),
      ]),
      left: (data.averages_count ?? names.size) - names.size,
    },
  };
}

function ranked(data: Data, say: Naming): Outcome {
  const parts = areParts([...data.top, ...data.bottom].map((row: Data) => row.result));
  const side = (rows: Data[]): Bar[] =>
    rows.map((row) => ({
      label: say.group(row.value), value: row.result, share: parts ? row.share : null,
    }));
  const top = side(data.top);
  // With few names the two ends are the same list read from both sides.
  const whole = data.categories <= data.top.length;
  return {
    figures: ADDS_UP.includes(data.measure.fn)
      ? [{ label: say.measure(data.measure), value: data.total }]
      : [],
    lists: whole
      ? [{ bars: top }]
      : [
          { title: say.word("highest"), bars: top },
          { title: say.word("lowest"), bars: side(data.bottom) },
        ],
  };
}

function compared(data: Data, say: Naming): Outcome {
  const sides = [data.first, data.second];
  return {
    figures: [
      { label: say.word("difference"), value: data.difference },
      ...(data.percent_change == null
        ? []
        : [{ label: say.word("change"), value: data.percent_change, kind: "change" as const }]),
    ],
    lists: [
      {
        title: say.measure(data.measure),
        bars: sides.map((side: Data) => ({ label: say.group(side.value, data.period), value: side.result })),
      },
    ],
  };
}

function overTime(data: Data, say: Naming): Outcome {
  const partial = edges(data.period, data.first_date, data.last_date);
  const last = data.series.length - 1;
  const known = data.series.filter((point: Data) => point.result !== null);
  return {
    figures: [],
    lists: [],
    line: known.length > 1
      ? {
          period: data.period,
          points: data.series.flatMap((point: Data, n: number) =>
            point.result === null
              ? []
              : [
                  {
                    label: point.period,
                    value: point.result,
                    rows: point.rows,
                    partial: (n === 0 && partial.start) || (n === last && partial.end),
                  },
                ],
          ),
        }
      : undefined,
    table: {
      head: [say.column(data.column), say.measure(data.measure), say.word("change")],
      kinds: ["text", "number", "change"],
      rows: data.series.map((point: Data) => [
        say.group(point.period, data.period),
        point.result,
        point.percent_change,
      ]),
    },
  };
}

function described(data: Data, say: Naming): Outcome {
  const facts: [OutcomeWord, string][] = [
    ["total", "sum"], ["average", "mean"], ["median", "median"], ["lowest", "min"], ["highest", "max"],
    ["filled", "count"], ["empty", "missing"], ["different", "unique"], ["mostOften", "top"],
  ];
  const rows = data.columns as Data[];
  const used = facts.filter(([, key]) => rows.some((row) => row[key] !== undefined));
  // The first and the last moment of a column of dates are told as days.
  const cell = (row: Data, key: string): Cell =>
    row.kind === "time" && typeof row[key] === "string"
      ? say.group(row[key].slice(0, 10), "day")
      : (row[key] ?? null);
  return {
    figures: [],
    lists: [],
    table: {
      head: [say.word("name"), ...used.map(([word]) => say.word(word))],
      kinds: ["text", ...used.map(() => "number" as const)],
      rows: rows.map((row) => [say.column(row.column), ...used.map(([, key]) => cell(row, key))]),
    },
  };
}

function relation(data: Data, say: Naming): Outcome {
  return {
    figures: [],
    lists: [],
    table: {
      head: [say.word("pair"), say.word("together"), say.word("rows")],
      kinds: ["text", "number", "number"],
      rows: data.pairs.map((pair: Data) => [
        `${say.column(pair.a)} – ${say.column(pair.b)}`,
        pair.r,
        pair.n,
      ]),
    },
  };
}

/** Results of the chart builder, which are kept in the log too. */
function charted(data: Data, say: Naming): Outcome {
  const { period } = data.x;
  const label = (key: string | null) => say.group(key, period);
  const names = data.series.map((one: Data) => (one.name === null && data.split === null ? say.measure(data.measure) : say.group(one.name)));
  const table: Outcome["table"] = {
    head: [say.column(data.x.column), ...names],
    kinds: ["text", ...names.map(() => "number" as const)],
    rows: data.categories.map((key: string | null, n: number) => [
      label(key),
      ...data.series.map((one: Data) => one.values[n]),
    ]),
  };
  const only = data.series.length === 1 ? data.series[0].values : null;
  if (only && !period) {
    return {
      figures: [],
      lists: [{ bars: data.categories.map((key: string | null, n: number) => ({ label: label(key), value: only[n] })) }],
      table,
    };
  }
  return { figures: [], lists: [], table };
}

const facts = (pairs: [string, number | null][]): Figure[] =>
  pairs.filter(([, value]) => value != null).map(([label, value]) => ({ label, value }));

/** `average` is the period that the question asked the average of, if it did. */
export function outcomeOf(
  operation: string | null | undefined,
  data: Data,
  say: Naming,
  average?: string | null,
): Outcome | null {
  if (!data || typeof data !== "object") return null;
  if (average && operation !== "ratio") {
    const outcome = outcomeOf(operation, data, say);
    return outcome && asAsked(outcome, data, say, average);
  }
  const word = say.word;
  switch (operation) {
    case "aggregate":
      return grouped(data, say);
    case "ranking":
      return ranked(data, say);
    case "compare":
      return compared(data, say);
    case "trend":
      return overTime(data, say);
    case "summary":
      return described(data, say);
    case "correlation":
      return relation(data, say);
    case "series":
      return charted(data, say);
    case "rows":
      return {
        figures: facts([[word("matching"), data.matched]]),
        lists: [],
        table: {
          head: [word("row"), ...data.columns.map((column: number) => say.column(column))],
          kinds: ["text", ...data.columns.map(() => "text" as const)],
          // The cells are told as the file writes them; an empty one is shown as such.
          rows: data.rows.map((row: Data) => [String(row.row), ...row.values.map((value: Cell) => value ?? "—")]),
          left: data.matched - data.rows.length,
        },
      };
    case "frequency":
      return {
        figures: facts([[word("different"), data.distinct]]),
        lists: [
          {
            title: say.column(data.column),
            bars: data.values.map((row: Data) => ({ label: say.group(row.value), value: row.count, share: row.percent })),
            left: data.distinct - data.values.length,
          },
        ],
      };
    case "distribution":
      return {
        figures: facts([
          [word("average"), data.mean], [word("median"), data.median ?? data.quantiles?.find((q: Data) => q.q === 0.5)?.value],
          [word("lowest"), data.min], [word("highest"), data.max],
        ]),
        lists: [
          {
            title: say.column(data.column),
            bars: data.histogram.map((bin: Data) => ({ label: say.range(bin.from, bin.to), value: bin.count })),
          },
        ],
      };
    case "ratio":
      return divided(data, say, average === "receipt");
    case "outliers":
      return {
        figures: facts([
          [word("unusual"), data.count], [word("usualFrom"), data.lower], [word("usualTo"), data.upper],
        ]),
        lists: [],
        table: data.examples.length
          ? {
              head: [word("row"), say.column(data.column)],
              kinds: ["number", "number"],
              rows: data.examples.map((one: Data) => [one.row, one.value]),
              left: data.count - data.examples.length,
            }
          : undefined,
      };
    case "crosstab":
      return {
        figures: facts([[word("rows"), data.total]]),
        lists: [],
        table: {
          head: [say.column(data.rows), ...data.column_values.map((name: string) => say.group(name))],
          kinds: ["text", ...data.column_values.map(() => "number" as const)],
          rows: data.row_values.map((name: string, n: number) => [say.group(name), ...data.counts[n]]),
        },
      };
    case "boxplot":
      return {
        figures: [],
        lists: [],
        table: {
          head: [
            data.by === null ? word("name") : say.column(data.by), word("lowest"), word("quarterLow"),
            word("median"), word("quarterHigh"), word("highest"), word("unusual"),
          ],
          kinds: ["text", "number", "number", "number", "number", "number", "number"],
          rows: data.boxes.map((box: Data) => [
            data.by === null ? say.column(data.column) : say.group(box.group),
            box.min, box.q1, box.median, box.q3, box.max, box.outliers,
          ]),
        },
      };
    case "rows":
      return { figures: facts([[word("matching"), data.matched]]), lists: [] };
    case "points":
      return { figures: facts([[word("points"), data.total]]), lists: [] };
    case "profile":
      return {
        figures: [
          { label: word("repeated"), value: data.duplicate_rows, note: "ofAll", part: data.rows },
          { label: word("share"), value: data.duplicate_percent, kind: "percent" },
        ],
        lists: [],
      };
    default:
      return null;
  }
}
