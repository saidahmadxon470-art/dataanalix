/**
 * Turns calculated values into a picture. Pure: it arranges the numbers it is given and never
 * makes one up, so the drawing and the table beside it always say the same.
 */
import type { ChartConfig } from "@dataanalix/shared-types";

import { NOTHING } from "@/lib/format";

type Value = number | null;
type Name = string | null;

export type SeriesData = {
  categories: Name[];
  series: { name: Name; values: Value[] }[];
  other: Value;
  total_categories: number;
};
export type PointsData = {
  points: { row: number; x: number; y: number; group: Name }[];
  total: number;
};
export type HistogramData = { histogram: { from: number; to: number; count: number }[] };
export type BoxData = {
  boxes: {
    group: Name;
    count: number;
    q1: number;
    median: number;
    q3: number;
    whisker_low: number;
    whisker_high: number;
    outliers: number;
    examples: { row: number; value: number }[];
  }[];
};
export type HeatmapData = { columns: number[]; pairs: { a: number; b: number; r: Value; n: number }[] };

/** Text the chart needs, already in the reader's language. */
export type Words = {
  column: (index: number) => string;
  /** The name of what is measured, for example "Sum of sales". */
  measure: string;
  empty: string;
  other: string;
  rows: string;
  min: string;
  q1: string;
  median: string;
  q3: string;
  max: string;
  outliers: string;
  format: (value: number) => string;
  /** A week or a month by its name, when the names are dates; `year` when it has to be told. */
  period?: (code: string, year: boolean) => string;
  /** What it is drawn on; a downloaded picture is always light. */
  look?: Look;
  /** On a phone: names under the columns stand steeper, or they would lie on each other. */
  narrow?: boolean;
};

export type Drawing = {
  option: Record<string, unknown>;
  table: { head: string[]; rows: string[][] };
  empty: boolean;
  /** Whether there is more than fits: the reader can zoom. */
  zoomable: boolean;
};

/**
 * Colours in an order whose neighbours stay apart for colour-blind readers, on light and on dark
 * (tests/contrast.test.ts); never cycled past the end.
 */
export const LOOKS = {
  light: {
    palette: ["#0c8387", "#d9692a", "#4f6bdc", "#b78103", "#b0407f", "#3f8f3a", "#8a5fd6", "#c9473d"],
    surface: "#ffffff",
    ink: "#101828",
    muted: "#4b5565",
    grid: "#dfe5ea",
    other: "#aab4bd",
    box: "#cfe9e8",
    /** Against, neither, together: two hues on either side of a neutral middle. */
    poles: ["#c9473d", "#f1f3f5", "#0c8387"],
  },
  dark: {
    palette: ["#35aaa8", "#f08c50", "#7e97f5", "#e3b23c", "#e07fb0", "#6cba62", "#ab8cf0", "#ee7468"],
    surface: "#182935",
    ink: "#ecf3f7",
    muted: "#b0c0cb",
    grid: "#33454f",
    other: "#6d7f8b",
    box: "#215257",
    poles: ["#c9473d", "#2a3b47", "#1f8f8d"],
  },
} as const;
export type Look = keyof typeof LOOKS;
const lookOf = (words: Words) => LOOKS[words.look ?? "light"];

/** In a scatter plot every colour meets every other: only three stay tellable apart. */
const SCATTER_GROUPS = 3;
const ZOOM_FROM = 25;
/** Up to this many, every category is named; past it the library skips what would collide. */
const ALL_NAMES = 24;
/** Axis labels and names stay inside these edges. */
const INSIDE = { outerBoundsMode: "same", outerBoundsContain: "all" };

const axisText = (words: Words) => ({ color: lookOf(words).muted, fontSize: 12 });
const valueAxis = (name: string, words: Words) => ({
  type: "value",
  name,
  nameLocation: "middle",
  nameTextStyle: axisText(words),
  axisLabel: { ...axisText(words), formatter: words.format },
  splitLine: { lineStyle: { color: lookOf(words).grid } },
});
const categoryAxis = (name: string, data: string[], words: Words) => ({
  type: "category",
  name,
  data,
  nameLocation: "middle",
  nameTextStyle: axisText(words),
  axisLabel: {
    ...axisText(words),
    width: 100,
    overflow: "truncate",
    interval: data.length <= ALL_NAMES ? 0 : "auto",
    hideOverlap: data.length > ALL_NAMES,
  },
  axisLine: { lineStyle: { color: lookOf(words).other } },
  axisTick: { alignWithLabel: true },
});

const tilted = (axis: ReturnType<typeof categoryAxis>, words: Words) =>
  axis.data.length > (words.narrow ? 3 : 5)
    ? { ...axis, axisLabel: { ...axis.axisLabel, rotate: words.narrow ? 65 : 30 } }
    : axis;

function base(config: ChartConfig, words: Words) {
  const { ink, palette, surface, grid } = lookOf(words);
  return {
    color: palette,
    textStyle: { color: ink, fontFamily: "system-ui, -apple-system, 'Segoe UI', sans-serif" },
    animationDuration: 300,
    title: config.title
      ? { text: config.title, left: "center", textStyle: { fontSize: 15, color: ink } }
      : undefined,
    // Drawn on the canvas, not as HTML: a category named "<img ...>" stays text.
    tooltip: {
      renderMode: "richText",
      confine: true,
      backgroundColor: surface,
      borderColor: grid,
      textStyle: { color: ink },
      valueFormatter: (value: unknown) => (typeof value === "number" ? words.format(value) : NOTHING),
    },
  };
}

const top = (config: ChartConfig, legend: boolean) => (config.title ? 34 : 8) + (legend ? 30 : 0);

const legendOf = (config: ChartConfig, names: string[], words: Words) => ({
  type: "scroll",
  top: config.title ? 30 : 4,
  data: names,
  textStyle: { color: lookOf(words).ink },
  pageTextStyle: { color: lookOf(words).muted },
});

const zoom = (axis: "xAxisIndex" | "yAxisIndex") => [
  { type: "slider", [axis]: 0, ...(axis === "xAxisIndex" ? { bottom: 4, height: 18 } : { width: 18 }) },
  // Ctrl + wheel, so that scrolling the page over a chart still scrolls the page.
  { type: "inside", [axis]: 0, zoomOnMouseWheel: "ctrl", moveOnMouseWheel: false },
];

/** The names of columns and slices. The year of a period is left out where all are of one year. */
function namesOf({ categories: codes }: SeriesData, words: Words, withYears = false): string[] {
  const known = codes.filter((code) => code !== null);
  const years = withYears || new Set(known.map((code) => code.slice(0, 4))).size > 1;
  return codes.map((code) =>
    code === null ? words.empty : words.period ? words.period(code, years) : code,
  );
}

function categories(
  config: Extract<ChartConfig, { type: "bar" | "hbar" | "line" | "area" | "stacked" }>,
  data: SeriesData,
  words: Words,
): Drawing {
  const look = lookOf(words);
  const across = config.type === "hbar";
  const line = config.type === "line" || config.type === "area";
  const stacked = config.type === "stacked" || (config.type === "area" && config.split != null);
  const split = config.split != null;
  // The rest, added up by the API, is one more bar: the chart then shows the whole.
  const rest = !line && data.other !== null;
  const names = namesOf(data, words);
  if (rest) names.push(words.other);
  const inTable = namesOf(data, words, true);
  if (rest) inTable.push(words.other);
  const series = data.series.map((item) => ({
    name: split ? (item.name ?? words.empty) : words.measure,
    values: rest ? [...item.values, data.other] : item.values,
  }));
  const legend = config.legend !== false && series.length > 1;
  const zoomable = names.length > ZOOM_FROM;

  const xName = config.x_label || words.column(config.x);
  const yName = config.y_label || words.measure;
  const category = categoryAxis(across ? yName : xName, names, words);
  const value = valueAxis(across ? xName : yName, words);
  // For bars lying down, the labels name the other axis.
  const horizontalValue = valueAxis(config.y_label || words.measure, words);
  const horizontalCategory = categoryAxis(config.x_label || words.column(config.x), names, words);

  const option = {
    ...base(config, words),
    tooltip: { ...base(config, words).tooltip, trigger: "axis" },
    legend: legend ? legendOf(config, series.map((s) => s.name), words) : undefined,
    grid: {
      top: top(config, legend) + 8,
      left: 16,
      right: zoomable && across ? 40 : 16,
      bottom: zoomable && !across ? 32 : 8,
      ...INSIDE,
    },
    xAxis: across ? { ...horizontalValue, nameGap: 12 } : { ...tilted(category, words), nameGap: 12 },
    yAxis: across
      ? { ...horizontalCategory, inverse: true, nameGap: 12 }
      : { ...value, nameGap: 12 },
    dataZoom: zoomable ? zoom(across ? "yAxisIndex" : "xAxisIndex") : undefined,
    series: series.map((item) => ({
      type: line ? "line" : "bar",
      name: item.name,
      stack: stacked ? "all" : undefined,
      data: item.values.map((v, at) =>
        rest && at === names.length - 1 ? { value: v, itemStyle: { color: look.other } } : v,
      ),
      ...(line
        ? {
            symbol: "circle",
            symbolSize: 8,
            showSymbol: names.length <= 60,
            connectNulls: false,
            lineStyle: { width: 2 },
            areaStyle: config.type === "area" ? { opacity: stacked ? 0.35 : 0.12 } : undefined,
          }
        : {
            barMaxWidth: 24,
            itemStyle: stacked
              ? { borderColor: look.surface, borderWidth: 1 }
              : { borderRadius: across ? [0, 4, 4, 0] : [4, 4, 0, 0] },
          }),
      label: {
        show: config.data_labels === true && names.length <= 30,
        position: stacked && !line ? "inside" : across ? "right" : "top",
        color: stacked && !line ? "#ffffff" : look.ink,
        fontSize: 11,
        formatter: (p: { value: unknown }) =>
          typeof p.value === "number" ? words.format(p.value) : "",
      },
      labelLayout: { hideOverlap: true },
    })),
  };
  return {
    option,
    zoomable,
    empty: series.every((s) => s.values.every((v) => v === null)),
    table: {
      head: [xName, ...series.map((s) => s.name)],
      rows: inTable.map((name, at) => [
        name,
        ...series.map((s) => (s.values[at] === null ? NOTHING : words.format(s.values[at]!))),
      ]),
    },
  };
}

function shares(
  config: Extract<ChartConfig, { type: "pie" | "donut" }>,
  data: SeriesData,
  words: Words,
): Drawing {
  const look = lookOf(words);
  const values = data.series[0]?.values ?? [];
  const slices = namesOf(data, words).map((name, at) => ({
    name,
    value: values[at] ?? null,
    itemStyle: undefined as { color: string } | undefined,
  }));
  if (data.other !== null) {
    slices.push({ name: words.other, value: data.other, itemStyle: { color: look.other } });
  }
  const legend = config.legend !== false;
  const total = slices.reduce((sum, slice) => sum + (slice.value ?? 0), 0);
  return {
    zoomable: false,
    empty: total <= 0,
    option: {
      ...base(config, words),
      tooltip: { ...base(config, words).tooltip, trigger: "item" },
      legend: legend ? legendOf(config, slices.map((s) => s.name), words) : undefined,
      series: [
        {
          type: "pie",
          name: config.y_label || words.measure,
          radius: config.type === "donut" ? ["40%", "65%"] : [0, "65%"],
          center: ["50%", `${legend ? 58 : 54}%`],
          itemStyle: { borderColor: look.surface, borderWidth: 2 },
          label: {
            show: true,
            color: look.ink,
            formatter: config.data_labels === true ? "{b}\n{d}%" : "{b}",
            width: 110,
            overflow: "truncate",
          },
          data: slices,
        },
      ],
    },
    table: {
      head: [config.x_label || words.column(config.x), config.y_label || words.measure],
      rows: slices.map((s) => [s.name, s.value === null ? NOTHING : words.format(s.value)]),
    },
  };
}

function scatter(
  config: Extract<ChartConfig, { type: "scatter" }>,
  data: PointsData,
  words: Words,
): Drawing {
  const look = lookOf(words);
  const sizes = new Map<Name, number>();
  for (const point of data.points) sizes.set(point.group, (sizes.get(point.group) ?? 0) + 1);
  const split = config.split != null;
  const largest = [...sizes].sort((a, b) => b[1] - a[1]).map(([name]) => name);
  const named = split ? largest.slice(0, SCATTER_GROUPS) : [null];
  const groups = named.map((key) => ({
    name: split ? (key ?? words.empty) : words.measure,
    color: undefined as string | undefined,
    points: split ? data.points.filter((p) => p.group === key) : data.points,
  }));
  if (split && largest.length > SCATTER_GROUPS) {
    const rest = data.points.filter((p) => !named.includes(p.group));
    groups.push({ name: words.other, color: look.other, points: rest });
  }
  const legend = config.legend !== false && groups.length > 1;
  const xName = config.x_label || words.column(config.x);
  const yName = config.y_label || words.column(config.y);
  return {
    zoomable: true,
    empty: data.points.length === 0,
    option: {
      ...base(config, words),
      tooltip: { ...base(config, words).tooltip, trigger: "item" },
      legend: legend ? legendOf(config, groups.map((g) => g.name), words) : undefined,
      grid: { top: top(config, legend) + 8, left: 16, right: 24, bottom: 8, ...INSIDE },
      xAxis: { ...valueAxis(xName, words), scale: true, nameGap: 12 },
      yAxis: { ...valueAxis(yName, words), scale: true, nameGap: 12 },
      dataZoom: [
        { type: "inside", xAxisIndex: 0, zoomOnMouseWheel: "ctrl", moveOnMouseWheel: false },
        { type: "inside", yAxisIndex: 0, zoomOnMouseWheel: "ctrl", moveOnMouseWheel: false },
      ],
      series: groups.map((group, at) => ({
        type: "scatter",
        name: group.name,
        symbolSize: 8,
        // Shape as well as colour tells the groups apart.
        symbol: ["circle", "triangle", "diamond", "rect"][at],
        itemStyle: { opacity: 0.75, color: group.color },
        data: group.points.map((p) => [p.x, p.y]),
      })),
    },
    table: {
      head: [words.rows, xName, yName, ...(split ? [words.column(config.split!)] : [])],
      rows: data.points.map((p) => [
        String(p.row),
        words.format(p.x),
        words.format(p.y),
        ...(split ? [p.group ?? words.empty] : []),
      ]),
    },
  };
}

function histogram(
  config: Extract<ChartConfig, { type: "histogram" }>,
  data: HistogramData,
  words: Words,
): Drawing {
  const look = lookOf(words);
  const names = data.histogram.map((b) => `${words.format(b.from)} – ${words.format(b.to)}`);
  const xName = config.x_label || words.column(config.x);
  const yName = config.y_label || words.rows;
  return {
    zoomable: false,
    empty: data.histogram.length === 0,
    option: {
      ...base(config, words),
      tooltip: { ...base(config, words).tooltip, trigger: "axis" },
      grid: { top: top(config, false) + 8, left: 16, right: 16, bottom: 8, ...INSIDE },
      xAxis: { ...tilted(categoryAxis(xName, names, words), words), nameGap: 12 },
      yAxis: { ...valueAxis(yName, words), nameGap: 12 },
      series: [
        {
          type: "bar",
          name: yName,
          barCategoryGap: 0,
          itemStyle: { borderColor: look.surface, borderWidth: 1 },
          label: { show: config.data_labels === true, position: "top", color: look.ink, fontSize: 11 },
          data: data.histogram.map((b) => b.count),
        },
      ],
    },
    table: {
      head: [xName, yName],
      rows: data.histogram.map((b, at) => [names[at], words.format(b.count)]),
    },
  };
}

function box(
  config: Extract<ChartConfig, { type: "box" }>,
  data: BoxData,
  words: Words,
): Drawing {
  const look = lookOf(words);
  const grouped = config.x != null;
  const names = data.boxes.map((b) =>
    grouped ? (b.group ?? words.empty) : words.column(config.y),
  );
  const yName = config.y_label || words.column(config.y);
  const xName = config.x_label || (grouped ? words.column(config.x!) : "");
  return {
    zoomable: false,
    empty: data.boxes.length === 0,
    option: {
      ...base(config, words),
      tooltip: { ...base(config, words).tooltip, trigger: "item" },
      grid: { top: top(config, false) + 8, left: 16, right: 16, bottom: 8, ...INSIDE },
      xAxis: { ...tilted(categoryAxis(xName, names, words), words), nameGap: 12 },
      yAxis: { ...valueAxis(yName, words), scale: true, nameGap: 12 },
      series: [
        {
          type: "boxplot",
          name: yName,
          itemStyle: { color: look.box, borderColor: look.palette[0], borderWidth: 2 },
          boxWidth: [7, 40],
          dimensions: ["", words.min, words.q1, words.median, words.q3, words.max],
          data: data.boxes.map((b) => [b.whisker_low, b.q1, b.median, b.q3, b.whisker_high]),
        },
        {
          type: "scatter",
          name: words.outliers,
          symbolSize: 8,
          itemStyle: { color: look.palette[1] },
          data: data.boxes.flatMap((b, at) => b.examples.map((e) => [at, e.value])),
        },
      ],
    },
    table: {
      head: [xName, words.rows, words.min, words.q1, words.median, words.q3, words.max, words.outliers],
      rows: data.boxes.map((b, at) => [
        names[at],
        words.format(b.count),
        ...[b.whisker_low, b.q1, b.median, b.q3, b.whisker_high, b.outliers].map(words.format),
      ]),
    },
  };
}

function heatmap(
  config: Extract<ChartConfig, { type: "heatmap" }>,
  data: HeatmapData,
  words: Words,
): Drawing {
  const look = lookOf(words);
  const names = data.columns.map(words.column);
  const at = new Map(data.columns.map((column, i) => [column, i]));
  // A pair's value serves both halves; a column against itself says nothing and stays blank.
  const cells = data.pairs.flatMap((p) => {
    if (p.r === null) return [];
    const [a, b] = [at.get(p.a)!, at.get(p.b)!];
    return [
      [a, b, p.r],
      [b, a, p.r],
    ];
  });
  return {
    zoomable: false,
    empty: cells.length === 0,
    option: {
      ...base(config, words),
      tooltip: { ...base(config, words).tooltip, trigger: "item" },
      grid: { top: top(config, false) + 8, left: 16, right: 16, bottom: 44, ...INSIDE },
      xAxis: { ...categoryAxis("", names, words), splitArea: { show: true } },
      yAxis: { ...categoryAxis("", names, words), inverse: true, splitArea: { show: true } },
      visualMap: {
        min: -1,
        max: 1,
        calculable: false,
        orient: "horizontal",
        left: "center",
        bottom: 4,
        inRange: { color: look.poles },
        text: ["+1", "−1"],
        textStyle: axisText(words),
      },
      series: [
        {
          type: "heatmap",
          name: config.method === "spearman" ? "Spearman" : "Pearson",
          // Dark ink on pale cells, white on strong ones: an outline would blur small digits.
          data: cells.map((value) => ({
            value,
            label: { color: Math.abs(value[2]) > 0.55 ? "#ffffff" : look.ink },
          })),
          itemStyle: { borderColor: look.surface, borderWidth: 2 },
          label: {
            show: true,
            formatter: (p: { value: number[] }) => words.format(p.value[2]),
          },
        },
      ],
    },
    table: {
      head: ["", ...names],
      rows: data.columns.map((a, i) => [
        names[i],
        ...data.columns.map((b) => {
          const pair = data.pairs.find(
            (p) => (p.a === a && p.b === b) || (p.a === b && p.b === a),
          );
          return pair?.r == null ? NOTHING : words.format(pair.r);
        }),
      ]),
    },
  };
}

export function draw(config: ChartConfig, data: unknown, words: Words): Drawing {
  switch (config.type) {
    case "pie":
    case "donut":
      return shares(config, data as SeriesData, words);
    case "scatter":
      return scatter(config, data as PointsData, words);
    case "histogram":
      return histogram(config, data as HistogramData, words);
    case "box":
      return box(config, data as BoxData, words);
    case "heatmap":
      return heatmap(config, data as HeatmapData, words);
    default:
      return categories(config, data as SeriesData, words);
  }
}
